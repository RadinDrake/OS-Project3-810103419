#pragma once

#include "event_logger.hpp"
#include "types.hpp"

#include <condition_variable>
#include <mutex>

namespace minijudge {

class ResourceManager {
public:
    ResourceManager(int cap_cpu, int cap_mem, int cap_gpu, EventLogger& logger)
        : cap_cpu_(cap_cpu), cap_mem_(cap_mem), cap_gpu_(cap_gpu), logger_(logger) {}

    void acquire(const Submission& sub, int worker_id) {
        std::unique_lock<std::mutex> lk(mtx_);
        if (!fits(sub)) {
            logger_.log("resource_wait", sub.id, worker_id, sub.cpu, sub.mem, sub.gpu);
            cv_.wait(lk, [&]() { return fits(sub); });
        }
        used_cpu_ += sub.cpu;
        used_mem_ += sub.mem;
        used_gpu_ += sub.gpu;
        logger_.log("resource_acquire", sub.id, worker_id, used_cpu_, used_mem_, used_gpu_);
    }

    void release(const Submission& sub, int worker_id) {
        {
            std::lock_guard<std::mutex> lk(mtx_);
            used_cpu_ -= sub.cpu;
            used_mem_ -= sub.mem;
            used_gpu_ -= sub.gpu;
            logger_.log("resource_release", sub.id, worker_id, used_cpu_, used_mem_, used_gpu_);
        }
        cv_.notify_all();
    }

    bool all_free() const {
        std::lock_guard<std::mutex> lk(mtx_);
        return used_cpu_ == 0 && used_mem_ == 0 && used_gpu_ == 0;
    }

private:
    bool fits(const Submission& sub) const {
        return (cap_cpu_ - used_cpu_) >= sub.cpu && (cap_mem_ - used_mem_) >= sub.mem &&
               (cap_gpu_ - used_gpu_) >= sub.gpu;
    }

    int cap_cpu_;
    int cap_mem_;
    int cap_gpu_;
    int used_cpu_ = 0;
    int used_mem_ = 0;
    int used_gpu_ = 0;
    mutable std::mutex mtx_;
    std::condition_variable cv_;
    EventLogger& logger_;
};

}  // namespace minijudge
