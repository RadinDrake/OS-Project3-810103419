#pragma once

#include "types.hpp"

#include <algorithm>
#include <mutex>
#include <string_view>
#include <vector>

namespace minijudge {

struct Event {
    double time_ms;
    std::string_view event;
    int id;
    int thread;
    int a;
    int b;
    int c;
};

class EventLogger {
public:
    explicit EventLogger(Clock::time_point start_time, size_t reserve_hint = 4096)
        : start_time_(start_time) {
        events_.reserve(reserve_hint);
    }

    // Leaf lock: never acquires any other lock. Captures monotonic timestamp inside
    // the lock so timestamps in events.csv are guaranteed non-decreasing and reflect
    // the exact serialized order of state transitions.
    Clock::time_point log(std::string_view name, int id, int thread, int a = 0, int b = 0,
                          int c = 0) {
        std::lock_guard<std::mutex> lk(mtx_);
        auto now = Clock::now();
        double ms = std::max(0.0, to_ms(now - start_time_));
        if (ms < last_time_ms_) {
            ms = last_time_ms_;
        } else {
            last_time_ms_ = ms;
        }
        events_.push_back(Event{ms, name, id, thread, a, b, c});
        return now;
    }

    const std::vector<Event>& events() const { return events_; }

private:
    Clock::time_point start_time_;
    mutable std::mutex mtx_;
    double last_time_ms_ = 0.0;
    std::vector<Event> events_;
};

}  // namespace minijudge
