#include "counter.hpp"

#include <atomic>
#include <barrier>
#include <iostream>
#include <mutex>
#include <thread>

namespace minijudge {

namespace {

constexpr int kIncrementsPerThread = 1000;

int run_broken() {
    std::atomic<int> counter{0};
    std::barrier<> sync_point(2);

    auto worker = [&]() {
        for (int i = 0; i < kIncrementsPerThread; ++i) {
            int local = counter.load(std::memory_order_relaxed);
            sync_point.arrive_and_wait();
            counter.store(local + 1, std::memory_order_relaxed);
            sync_point.arrive_and_wait();
        }
    };

    std::thread t1(worker);
    std::thread t2(worker);
    t1.join();
    t2.join();
    return counter.load(std::memory_order_relaxed);
}

int run_fixed() {
    int counter = 0;
    std::mutex mtx;

    auto worker = [&]() {
        for (int i = 0; i < kIncrementsPerThread; ++i) {
            std::lock_guard<std::mutex> lk(mtx);
            ++counter;
        }
    };

    std::thread t1(worker);
    std::thread t2(worker);
    t1.join();
    t2.join();
    return counter;
}

int run_fetch_add() {
    std::atomic<int> counter{0};

    auto worker = [&]() {
        for (int i = 0; i < kIncrementsPerThread; ++i) {
            counter.fetch_add(1, std::memory_order_relaxed);
        }
    };

    std::thread t1(worker);
    std::thread t2(worker);
    t1.join();
    t2.join();
    return counter.load(std::memory_order_relaxed);
}

}  // namespace

int run_counter_experiment() {
    const int expected = 2 * kIncrementsPerThread;
    const int broken = run_broken();
    const int fixed = run_fixed();
    const int fetch_add = run_fetch_add();

    std::cout << "Expected=" << expected << " Broken=" << broken << " Fixed=" << fixed
              << " FetchAdd=" << fetch_add << '\n';
    return 0;
}

}  // namespace minijudge
