#pragma once

#include "event_logger.hpp"
#include "types.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#include <vector>

namespace minijudge {

class Scoreboard {
public:
    Scoreboard(BoardMode mode, EventLogger& logger, size_t reserve_hint = 256)
        : mode_(mode), logger_(logger) {
        results_.reserve(reserve_hint);
    }

    void commit_result(ResultRow row, int worker_id) {
        if (mode_ == BoardMode::Global) {
            auto t_req = Clock::now();
            std::lock_guard<std::mutex> lk(global_mtx_);
            auto t_enter = logger_.log("write_enter", -1, worker_id, 0, 1, 0);
            row.commit_wait_ms = std::max(0.0, to_ms(t_enter - t_req));
            apply_commit(row, worker_id);
            logger_.log("write_exit", -1, worker_id, 0, 0, 0);
            return;
        }

        auto t_req = Clock::now();
        Clock::time_point t_enter;
        {
            std::unique_lock<std::mutex> lk(rw_mtx_);
            ++waiting_writers_;
            logger_.log("write_wait", -1, worker_id, active_readers_, writing_ ? 1 : 0,
                        waiting_writers_);
            can_write_cv_.wait(lk, [&]() { return !writing_ && active_readers_ == 0; });
            --waiting_writers_;
            writing_ = true;
            t_enter = logger_.log("write_enter", -1, worker_id, active_readers_, 1,
                                  waiting_writers_);
        }

        row.commit_wait_ms = std::max(0.0, to_ms(t_enter - t_req));
        apply_commit(row, worker_id);

        {
            std::lock_guard<std::mutex> lk(rw_mtx_);
            writing_ = false;
            logger_.log("write_exit", -1, worker_id, active_readers_, 0, waiting_writers_);
            if (waiting_writers_ > 0) {
                can_write_cv_.notify_one();
            } else {
                can_read_cv_.notify_all();
            }
        }
    }

    void read_snapshot(int reader_id, int read_ms) {
        if (mode_ == BoardMode::Global) {
            std::lock_guard<std::mutex> lk(global_mtx_);
            logger_.log("read_enter", -1, reader_id, 1, 0, 0);
            inspect_snapshot(read_ms);
            logger_.log("read_exit", -1, reader_id, 0, 0, 0);
            return;
        }

        {
            std::unique_lock<std::mutex> lk(rw_mtx_);
            can_read_cv_.wait(lk, [&]() { return !writing_ && waiting_writers_ == 0; });
            ++active_readers_;
            logger_.log("read_enter", -1, reader_id, active_readers_, 0, waiting_writers_);
        }

        inspect_snapshot(read_ms);

        {
            std::lock_guard<std::mutex> lk(rw_mtx_);
            --active_readers_;
            logger_.log("read_exit", -1, reader_id, active_readers_, 0, waiting_writers_);
            if (active_readers_ == 0 && waiting_writers_ > 0) {
                can_write_cv_.notify_one();
            }
        }
    }

    const std::vector<ResultRow>& results() const { return results_; }
    int completed() const { return completed_; }
    int accepted() const { return accepted_; }
    long long reads() const { return reads_.load(std::memory_order_relaxed); }
    int bad_reads() const { return bad_reads_.load(std::memory_order_relaxed); }

private:
    void apply_commit(const ResultRow& row, int worker_id) {
        results_.push_back(row);
        ++completed_;
        if (row.accepted == 1) {
            ++accepted_;
        }
        logger_.log("commit", row.id, worker_id, row.accepted, 0, 0);
    }

    void inspect_snapshot(int read_ms) {
        const size_t n1 = results_.size();
        const int c1 = completed_;
        const int a1 = accepted_;
        if (read_ms > 0) {
            std::this_thread::sleep_for(std::chrono::milliseconds(read_ms));
        }
        const size_t n2 = results_.size();
        const int c2 = completed_;
        const int a2 = accepted_;
        int sum_acc = 0;
        for (const auto& r : results_) {
            sum_acc += r.accepted;
        }
        reads_.fetch_add(1, std::memory_order_relaxed);
        if (n1 != n2 || c1 != c2 || a1 != a2 || static_cast<int>(n2) != c2 || sum_acc != a2) {
            bad_reads_.fetch_add(1, std::memory_order_relaxed);
        }
    }

    BoardMode mode_;
    EventLogger& logger_;

    std::mutex global_mtx_;

    std::mutex rw_mtx_;
    std::condition_variable can_read_cv_;
    std::condition_variable can_write_cv_;
    int active_readers_ = 0;
    bool writing_ = false;
    int waiting_writers_ = 0;

    std::vector<ResultRow> results_;
    int completed_ = 0;
    int accepted_ = 0;
    std::atomic<long long> reads_{0};
    std::atomic<int> bad_reads_{0};
};

}  // namespace minijudge
