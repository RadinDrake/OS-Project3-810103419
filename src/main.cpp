#include "cli.hpp"
#include "counter.hpp"
#include "engine.hpp"

#include <iostream>
#include <string>

int main(int argc, char* argv[]) {
    auto parsed = minijudge::parse_args(argc, argv);
    switch (parsed.status) {
        case minijudge::ParseStatus::ShowHelp:
            std::cout << minijudge::usage_text();
            return 0;
        case minijudge::ParseStatus::Error:
            std::cerr << "Error: " << parsed.error << "\n\n" << minijudge::usage_text();
            return 1;
        case minijudge::ParseStatus::RunCounter:
            return minijudge::run_counter_experiment();
        case minijudge::ParseStatus::RunSimulation: {
            std::string error;
            int code = minijudge::run_simulation(parsed.config, error);
            if (code != 0) {
                std::cerr << "Error: " << error << '\n';
            }
            return code;
        }
    }
    return 1;
}
