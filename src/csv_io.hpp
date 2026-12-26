#pragma once

#include "event_logger.hpp"
#include "types.hpp"

#include <string>
#include <vector>

namespace minijudge {

bool load_submissions_csv(const std::string& path, std::vector<Submission>& out,
                          std::string& error);

bool write_outputs(const std::string& out_dir, const std::vector<ResultRow>& results,
                   const Summary& summary, const std::vector<Event>& events, std::string& error);

}  // namespace minijudge
