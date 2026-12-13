// Secondary translation unit included in tests to verify header-only ODR safety.
#ifdef IS_AI_AGENT_USE_SINGLE_HEADER
#include "is_ai_agent.hpp"
#else
#include <is_ai_agent/is_ai_agent.hpp>
#endif

#include <map>
#include <string>

namespace test_odr {

bool check_claude_from_second_tu() {
    const std::map<std::string, std::string> env = {{"CLAUDECODE", "1"}};
    const auto agent = is_ai_agent::Detector::from_env(env).detect();
    return agent.has_value() && agent->is(is_ai_agent::AgentId::ClaudeCode);
}

} // namespace test_odr
