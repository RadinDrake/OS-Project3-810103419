#include "engine.hpp"

#include "bounded_queue.hpp"
#include "csv_io.hpp"
#include "event_logger.hpp"
#include "resource_manager.hpp"
#include "scoreboard.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <mutex>
#include <semaphore>
#include <thread>
#include <vector>

namespace minijudge {

int run_simulation(const Config& config, std::string& error) {
    std::vector<Submission> submissions;
    if (!load_submissions_csv(config.input_path, submissions, error)) {
        return 1;
    }

    const size_t n_subs = submissions.size();
    const auto sim_start = Clock::now();
    EventLogger logger(sim_start, std::max<size_t>(1024, n_subs * 16 + 256));
    BoundedQueue queue(config.queue_cap, logger);
    ResourceManager resource_mgr(config.cap_cpu, config.cap_mem, config.cap_gpu, logger);
    Scoreboard scoreboard(config.board, logger, n_subs);

    std::counting_semaphore<> slot_sem(config.slots);
    std::mutex slot_log_mtx;
    int active_slots = 0;

    std::atomic<size_t> next_submission{0};
    std::atomic<int> rejected_count{0};
    std::atomic<bool> stop_readers{false};

    std::vector<std::thread> reader_threads;
    std::vector<std::thread> worker_threads;
    std::vector<std::thread> producer_threads;
    reader_threads.reserve(static_cast<size_t>(config.readers));
    worker_threads.reserve(static_cast<size_t>(config.workers));
    producer_threads.reserve(static_cast<size_t>(config.producers));

    for (int r = 0; r < config.readers; ++r) {
        reader_threads.emplace_back([&, r]() {
            while (!stop_readers.load(std::memory_order_acquire)) {
                scoreboard.read_snapshot(r, config.read_ms);
                if (stop_readers.load(std::memory_order_acquire)) {
                    break;
                }
                std::this_thread::sleep_for(std::chrono::milliseconds(2));
            }
        });
    }

    for (int w = 0; w < config.workers; ++w) {
        worker_threads.emplace_back([&, w]() {
            while (true) {
                auto [job, t_deq] = queue.pop(w);
                if (job.id == -1) {
                    break;
                }

                logger.log("request", job.id, w, job.cpu, job.mem, job.gpu);

                if (config.mode == AllocMode::Slots) {
                    slot_sem.acquire();
                    {
                        std::lock_guard<std::mutex> lk(slot_log_mtx);
                        ++active_slots;
                        logger.log("slot_acquire", job.id, w, active_slots, 0, 0);
                    }
                } else {
                    resource_mgr.acquire(job, w);
                }

                const auto t_run_start = logger.log("run_start", job.id, w, 0, 0, 0);
                if (job.duration_ms > 0) {
                    std::this_thread::sleep_for(std::chrono::milliseconds(job.duration_ms));
                }
                const auto t_run_end = logger.log("run_end", job.id, w, 0, 0, 0);

                // Release all capacity before committing result to the scoreboard.
                if (config.mode == AllocMode::Slots) {
                    {
                        std::lock_guard<std::mutex> lk(slot_log_mtx);
                        --active_slots;
                        logger.log("slot_release", job.id, w, active_slots, 0, 0);
                    }
                    slot_sem.release();
                } else {
                    resource_mgr.release(job, w);
                }

                ResultRow row;
                row.id = job.id;
                row.user = job.user;
                row.accepted = job.accepted;
                row.cpu = job.cpu;
                row.mem = job.mem;
                row.gpu = job.gpu;
                row.worker = w;
                row.queue_ms = std::max(0.0, to_ms(t_deq - job.submit_time));
                row.resource_ms = std::max(0.0, to_ms(t_run_start - t_deq));
                row.run_ms = std::max(0.0, to_ms(t_run_end - t_run_start));
                row.total_ms = std::max(0.0, to_ms(t_run_end - job.submit_time));

                scoreboard.commit_result(row, w);
            }
        });
    }

    for (int p = 0; p < config.producers; ++p) {
        producer_threads.emplace_back([&, p]() {
            while (true) {
                const size_t idx = next_submission.fetch_add(1, std::memory_order_relaxed);
                if (idx >= n_subs) {
                    break;
                }
                Submission sub = submissions[idx];
                if (sub.cpu > config.cap_cpu || sub.mem > config.cap_mem ||
                    sub.gpu > config.cap_gpu) {
                    logger.log("reject", sub.id, p, 0, 0, 0);
                    rejected_count.fetch_add(1, std::memory_order_relaxed);
                    continue;
                }
                sub.submit_time = logger.log("submit", sub.id, p, 0, 0, 0);
                queue.push(sub, p);
            }
        });
    }

    for (auto& t : producer_threads) {
        t.join();
    }

    Submission sentinel;
    sentinel.id = -1;
    for (int w = 0; w < config.workers; ++w) {
        queue.push(sentinel, -1);
    }

    for (auto& t : worker_threads) {
        t.join();
    }
    const auto elapsed_end = Clock::now();

    stop_readers.store(true, std::memory_order_release);
    for (auto& t : reader_threads) {
        t.join();
    }
    const auto full_elapsed_end = Clock::now();

    if (!resource_mgr.all_free()) {
        error = "Internal invariant violation: resources not fully released at shutdown";
        return 1;
    }

    const auto& results = scoreboard.results();
    Summary summary;
    summary.input = static_cast<int>(n_subs);
    summary.rejected = rejected_count.load(std::memory_order_relaxed);
    summary.completed = scoreboard.completed();
    summary.accepted = scoreboard.accepted();
    summary.bad_reads = scoreboard.bad_reads();
    summary.reads = scoreboard.reads();
    summary.elapsed_ms = std::max(0.0, to_ms(elapsed_end - sim_start));
    summary.full_elapsed_ms = std::max(summary.elapsed_ms, to_ms(full_elapsed_end - sim_start));

    if (summary.completed > 0 && summary.elapsed_ms > 0.0) {
        summary.throughput = 1000.0 * static_cast<double>(summary.completed) / summary.elapsed_ms;
    }

    if (!results.empty()) {
        double sum_q = 0.0;
        double sum_r = 0.0;
        double sum_c = 0.0;
        for (const auto& r : results) {
            sum_q += r.queue_ms;
            sum_r += r.resource_ms;
            sum_c += r.commit_wait_ms;
        }
        const double inv = 1.0 / static_cast<double>(results.size());
        summary.mean_queue_ms = sum_q * inv;
        summary.mean_resource_ms = sum_r * inv;
        summary.mean_commit_wait_ms = sum_c * inv;
    }
    summary.config = config;

    if (!write_outputs(config.out_dir, results, summary, logger.events(), error)) {
        return 1;
    }

    return 0;
}

}  // namespace minijudge
