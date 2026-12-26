#pragma once

#include "types.hpp"

#include <string>

namespace minijudge {

enum class ParseStatus {
    RunSimulation,
    RunCounter,
    ShowHelp,
    Error
};

struct ParseResult {
    ParseStatus status = ParseStatus::RunSimulation;
    Config config;
    std::string error;
};

ParseResult parse_args(int argc, char* argv[]);
std::string usage_text();

}  // namespace minijudge
