#pragma once

#include "event_logger.hpp"
#include "types.hpp"

#include <mutex>
#include <queue>
#include <semaphore>
#include <utility>

namespace minijudge {

class BoundedQueue {
public:
    BoundedQueue(int capacity, EventLogger& logger)
        : empty_slots_(capacity), full_slots_(0), logger_(logger) {}

    void push(const Submission& sub, int thread_id) {
        empty_slots_.acquire();
        {
            std::lock_guard<std::mutex> lk(mtx_);
            queue_.push(sub);
            const int size = static_cast<int>(queue_.size());
            logger_.log("enqueue", sub.id, thread_id, size, 0, 0);
        }
        full_slots_.release();
    }

    std::pair<Submission, Clock::time_point> pop(int worker_id) {
        full_slots_.acquire();
        Submission sub;
        Clock::time_point deq_time;
        {
            std::lock_guard<std::mutex> lk(mtx_);
            sub = queue_.front();
            queue_.pop();
            const int size = static_cast<int>(queue_.size());
            deq_time = logger_.log("dequeue", sub.id, worker_id, size, 0, 0);
        }
        empty_slots_.release();
        return {sub, deq_time};
    }

private:
    std::counting_semaphore<> empty_slots_;
    std::counting_semaphore<> full_slots_;
    std::mutex mtx_;
    std::queue<Submission> queue_;
    EventLogger& logger_;
};

}  // namespace minijudge
