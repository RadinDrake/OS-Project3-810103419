#include "csv_io.hpp"

#include <charconv>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <string_view>
#include <unordered_set>

namespace minijudge {

namespace {

constexpr std::string_view kExpectedHeader = "id,user,cpu,mem,gpu,duration_ms,accepted";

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

void strip_cr(std::string& line) {
    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }
}

bool split_7_fields(std::string_view line, std::string_view fields[7]) {
    size_t start = 0;
    for (int i = 0; i < 6; ++i) {
        size_t pos = line.find(',', start);
        if (pos == std::string_view::npos) {
            return false;
        }
        fields[i] = line.substr(start, pos - start);
        start = pos + 1;
    }
    if (line.find(',', start) != std::string_view::npos) {
        return false;
    }
    fields[6] = line.substr(start);
    return true;
}

}  // namespace

bool load_submissions_csv(const std::string& path, std::vector<Submission>& out,
                          std::string& error) {
    std::ifstream in(path);
    if (!in.is_open()) {
        error = "Failed to open input CSV: " + path;
        return false;
    }

    std::string header;
    if (!std::getline(in, header)) {
        error = "Input CSV is empty (missing header): " + path;
        return false;
    }
    strip_cr(header);
    if (header != kExpectedHeader) {
        error = "Invalid CSV header: expected '" + std::string(kExpectedHeader) + "', got '" +
                header + "'";
        return false;
    }

    out.clear();
    std::unordered_set<int> seen_ids;
    std::string line;
    size_t line_num = 1;

    while (std::getline(in, line)) {
        ++line_num;
        strip_cr(line);

        if (line.empty()) {
            // Allow a trailing empty line only if EOF has been reached.
            if (in.peek() == std::char_traits<char>::eof()) {
                break;
            }
            error = "Empty line at line " + std::to_string(line_num);
            return false;
        }

        std::string_view fields[7];
        if (!split_7_fields(line, fields)) {
            error = "Invalid column count at line " + std::to_string(line_num);
            return false;
        }

        int vals[7];
        for (int i = 0; i < 7; ++i) {
            if (!parse_strict_int(fields[i], vals[i])) {
                error = "Invalid integer value '" + std::string(fields[i]) + "' at line " +
                        std::to_string(line_num) + ", column " + std::to_string(i + 1);
                return false;
            }
        }

        Submission sub;
        sub.id = vals[0];
        sub.user = vals[1];
        sub.cpu = vals[2];
        sub.mem = vals[3];
        sub.gpu = vals[4];
        sub.duration_ms = vals[5];
        sub.accepted = vals[6];

        if (sub.id <= 0) {
            error = "Submission id must be positive at line " + std::to_string(line_num);
            return false;
        }
        if (sub.user <= 0) {
            error = "User id must be positive at line " + std::to_string(line_num);
            return false;
        }
        if (sub.cpu < 0 || sub.mem < 0 || sub.gpu < 0 || sub.duration_ms < 0) {
            error = "Resource requirements and duration_ms must be non-negative at line " +
                    std::to_string(line_num);
            return false;
        }
        if (sub.accepted != 0 && sub.accepted != 1) {
            error = "Field 'accepted' must be 0 or 1 at line " + std::to_string(line_num);
            return false;
        }
        if (!seen_ids.insert(sub.id).second) {
            error = "Duplicate submission id " + std::to_string(sub.id) + " at line " +
                    std::to_string(line_num);
            return false;
        }

        out.push_back(sub);
    }

    return true;
}

bool write_outputs(const std::string& out_dir, const std::vector<ResultRow>& results,
                   const Summary& summary, const std::vector<Event>& events, std::string& error) {
    namespace fs = std::filesystem;
    std::error_code ec;
    fs::create_directories(out_dir, ec);
    if (ec) {
        error = "Failed to create output directory '" + out_dir + "': " + ec.message();
        return false;
    }

    const fs::path base(out_dir);

    // 1. results.csv
    {
        std::ofstream f(base / "results.csv");
        if (!f.is_open()) {
            error = "Failed to open results.csv for writing";
            return false;
        }
        f << "id,user,accepted,cpu,mem,gpu,worker,queue_ms,resource_ms,run_ms,total_ms,"
             "commit_wait_ms\n";
        f << std::fixed << std::setprecision(3);
        for (const auto& r : results) {
            f << r.id << ',' << r.user << ',' << r.accepted << ',' << r.cpu << ',' << r.mem << ','
              << r.gpu << ',' << r.worker << ',' << r.queue_ms << ',' << r.resource_ms << ','
              << r.run_ms << ',' << r.total_ms << ',' << r.commit_wait_ms << '\n';
        }
        if (!f.good()) {
            error = "Failed while writing results.csv";
            return false;
        }
    }

    // 2. summary.csv
    {
        std::ofstream f(base / "summary.csv");
        if (!f.is_open()) {
            error = "Failed to open summary.csv for writing";
            return false;
        }
        f << "input,rejected,completed,accepted,bad_reads,reads,elapsed_ms,full_elapsed_ms,"
             "throughput,mean_queue_ms,mean_resource_ms,mean_commit_wait_ms,workers,queue,slots,"
             "cpu,mem,gpu,mode,board\n";
        f << std::fixed << std::setprecision(3);
        f << summary.input << ',' << summary.rejected << ',' << summary.completed << ','
          << summary.accepted << ',' << summary.bad_reads << ',' << summary.reads << ','
          << summary.elapsed_ms << ',' << summary.full_elapsed_ms << ',' << summary.throughput
          << ',' << summary.mean_queue_ms << ',' << summary.mean_resource_ms << ','
          << summary.mean_commit_wait_ms << ',' << summary.config.workers << ','
          << summary.config.queue_cap << ',' << summary.config.slots << ','
          << summary.config.cap_cpu << ',' << summary.config.cap_mem << ','
          << summary.config.cap_gpu << ',' << to_string(summary.config.mode) << ','
          << to_string(summary.config.board) << '\n';
        if (!f.good()) {
            error = "Failed while writing summary.csv";
            return false;
        }
    }

    // 3. events.csv
    {
        std::ofstream f(base / "events.csv");
        if (!f.is_open()) {
            error = "Failed to open events.csv for writing";
            return false;
        }
        f << "time_ms,event,id,thread,a,b,c\n";
        f << std::fixed << std::setprecision(3);
        for (const auto& e : events) {
            f << e.time_ms << ',' << e.event << ',' << e.id << ',' << e.thread << ',' << e.a << ','
              << e.b << ',' << e.c << '\n';
        }
        if (!f.good()) {
            error = "Failed while writing events.csv";
            return false;
        }
    }

    return true;
}

}  // namespace minijudge
