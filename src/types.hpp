#pragma once

#include <chrono>
#include <string>

namespace minijudge {

using Clock = std::chrono::steady_clock;

inline double to_ms(Clock::duration d) {
    return std::chrono::duration<double, std::milli>(d).count();
}

enum class AllocMode {
    Slots,
    Multi
};

enum class BoardMode {
    Global,
    RW
};

inline std::string to_string(AllocMode mode) {
    return mode == AllocMode::Slots ? "slots" : "multi";
}

inline std::string to_string(BoardMode mode) {
    return mode == BoardMode::Global ? "global" : "rw";
}

struct Config {
    std::string input_path = "workloads/mixed.csv";
    std::string out_dir = "runs/demo";
    AllocMode mode = AllocMode::Multi;
    BoardMode board = BoardMode::RW;
    int producers = 4;
    int workers = 8;
    int queue_cap = 4;
    int slots = 3;
    int readers = 3;
    int read_ms = 3;
    int cap_cpu = 8;
    int cap_mem = 16;
    int cap_gpu = 2;
};

struct Submission {
    int id = -1;
    int user = 0;
    int cpu = 0;
    int mem = 0;
    int gpu = 0;
    int duration_ms = 0;
    int accepted = 0;
    Clock::time_point submit_time{};
};

struct ResultRow {
    int id = 0;
    int user = 0;
    int accepted = 0;
    int cpu = 0;
    int mem = 0;
    int gpu = 0;
    int worker = 0;
    double queue_ms = 0.0;
    double resource_ms = 0.0;
    double run_ms = 0.0;
    double total_ms = 0.0;
    double commit_wait_ms = 0.0;
};

struct Summary {
    int input = 0;
    int rejected = 0;
    int completed = 0;
    int accepted = 0;
    int bad_reads = 0;
    long long reads = 0;
    double elapsed_ms = 0.0;
    double full_elapsed_ms = 0.0;
    double throughput = 0.0;
    double mean_queue_ms = 0.0;
    double mean_resource_ms = 0.0;
    double mean_commit_wait_ms = 0.0;
    Config config;
};

}  // namespace minijudge
