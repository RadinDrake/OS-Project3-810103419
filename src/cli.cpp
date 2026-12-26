#include "cli.hpp"

#include <charconv>
#include <string_view>

namespace minijudge {

namespace {

bool parse_strict_int(std::string_view s, int& out) {
    if (s.empty()) {
        return false;
    }
    int value = 0;
    auto [ptr, ec] = std::from_chars(s.data(), s.data() + s.size(), value);
    if (ec != std::errc{} || ptr != s.data() + s.size()) {
        return false;
    }
    out = value;
    return true;
}

}  // namespace

std::string usage_text() {
    return "Usage:\n"
           "  ./minijudge counter\n"
           "  ./minijudge [options]\n\n"
           "Options:\n"
           "  --input <path>        Input CSV file (default: workloads/mixed.csv)\n"
           "  --out <dir>           Output directory (default: runs/demo)\n"
           "  --mode <slots|multi>  Capacity allocation mode (default: multi)\n"
           "  --board <global|rw>   Scoreboard sync mode (default: rw)\n"
           "  --producers <int>     Number of producer threads, > 0 (default: 4)\n"
           "  --workers <int>       Number of worker threads, > 0 (default: 8)\n"
           "  --queue <int>         Bounded queue capacity, > 0 (default: 4)\n"
           "  --slots <int>         Concurrent judging slots in slots mode, > 0 (default: 3)\n"
           "  --readers <int>       Number of reader threads, >= 0 (default: 3)\n"
           "  --read-ms <int>       Reader hold time in ms, >= 0 (default: 3)\n"
           "  --cpu <int>           Total CPU capacity, > 0 (default: 8)\n"
           "  --mem <int>           Total MEM capacity, > 0 (default: 16)\n"
           "  --gpu <int>           Total GPU capacity, >= 0 (default: 2)\n"
           "  -h, --help            Show this help message\n";
}

ParseResult parse_args(int argc, char* argv[]) {
    ParseResult res;

    if (argc >= 2 && std::string_view(argv[1]) == "counter") {
        if (argc > 2) {
            res.status = ParseStatus::Error;
            res.error = "Unexpected arguments after 'counter'";
            return res;
        }
        res.status = ParseStatus::RunCounter;
        return res;
    }

    auto require_value = [&](int& i, std::string_view flag, std::string_view& val) -> bool {
        if (i + 1 >= argc) {
            res.status = ParseStatus::Error;
            res.error = "Missing value for option " + std::string(flag);
            return false;
        }
        val = argv[++i];
        return true;
    };

    auto parse_int_opt = [&](int& i, std::string_view flag, int& target, int min_val) -> bool {
        std::string_view val;
        if (!require_value(i, flag, val)) {
            return false;
        }
        int parsed = 0;
        if (!parse_strict_int(val, parsed)) {
            res.status = ParseStatus::Error;
            res.error = "Invalid integer value '" + std::string(val) + "' for " + std::string(flag);
            return false;
        }
        if (parsed < min_val) {
            res.status = ParseStatus::Error;
            res.error = "Option " + std::string(flag) + " must be >= " + std::to_string(min_val) +
                        " (got " + std::to_string(parsed) + ")";
            return false;
        }
        target = parsed;
        return true;
    };

    for (int i = 1; i < argc; ++i) {
        std::string_view arg(argv[i]);
        if (arg == "-h" || arg == "--help") {
            res.status = ParseStatus::ShowHelp;
            return res;
        } else if (arg == "--input") {
            std::string_view val;
            if (!require_value(i, arg, val)) return res;
            if (val.empty()) {
                res.status = ParseStatus::Error;
                res.error = "Option --input cannot be empty";
                return res;
            }
            res.config.input_path = std::string(val);
        } else if (arg == "--out") {
            std::string_view val;
            if (!require_value(i, arg, val)) return res;
            if (val.empty()) {
                res.status = ParseStatus::Error;
                res.error = "Option --out cannot be empty";
                return res;
            }
            res.config.out_dir = std::string(val);
        } else if (arg == "--mode") {
            std::string_view val;
            if (!require_value(i, arg, val)) return res;
            if (val == "slots") {
                res.config.mode = AllocMode::Slots;
            } else if (val == "multi") {
                res.config.mode = AllocMode::Multi;
            } else {
                res.status = ParseStatus::Error;
                res.error = "Invalid --mode '" + std::string(val) + "' (expected 'slots' or 'multi')";
                return res;
            }
        } else if (arg == "--board") {
            std::string_view val;
            if (!require_value(i, arg, val)) return res;
            if (val == "global") {
                res.config.board = BoardMode::Global;
            } else if (val == "rw") {
                res.config.board = BoardMode::RW;
            } else {
                res.status = ParseStatus::Error;
                res.error = "Invalid --board '" + std::string(val) + "' (expected 'global' or 'rw')";
                return res;
            }
        } else if (arg == "--producers") {
            if (!parse_int_opt(i, arg, res.config.producers, 1)) return res;
        } else if (arg == "--workers") {
            if (!parse_int_opt(i, arg, res.config.workers, 1)) return res;
        } else if (arg == "--queue") {
            if (!parse_int_opt(i, arg, res.config.queue_cap, 1)) return res;
        } else if (arg == "--slots") {
            if (!parse_int_opt(i, arg, res.config.slots, 1)) return res;
        } else if (arg == "--readers") {
            if (!parse_int_opt(i, arg, res.config.readers, 0)) return res;
        } else if (arg == "--read-ms") {
            if (!parse_int_opt(i, arg, res.config.read_ms, 0)) return res;
        } else if (arg == "--cpu") {
            if (!parse_int_opt(i, arg, res.config.cap_cpu, 1)) return res;
        } else if (arg == "--mem") {
            if (!parse_int_opt(i, arg, res.config.cap_mem, 1)) return res;
        } else if (arg == "--gpu") {
            if (!parse_int_opt(i, arg, res.config.cap_gpu, 0)) return res;
        } else {
            res.status = ParseStatus::Error;
            res.error = "Unknown option: " + std::string(arg);
            return res;
        }
    }

    return res;
}

}  // namespace minijudge
