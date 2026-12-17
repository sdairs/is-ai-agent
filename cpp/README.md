# is-ai-agent (C++17)

Header-only C++17 library with **zero dependencies** to detect whether the current process is being invoked by an AI coding agent and identify which one.

## Integration

### Option 1: CMake `FetchContent` (direct from repository root)

```cmake
include(FetchContent)
FetchContent_Declare(
    is_ai_agent
    GIT_REPOSITORY https://github.com/sdairs/is-ai-agent.git
    GIT_TAG        v0.10.0
)
FetchContent_MakeAvailable(is_ai_agent)

target_link_libraries(my_app PRIVATE is_ai_agent::is_ai_agent)
```

### Option 2: Amalgamated Single Header

Copy `cpp/single_include/is_ai_agent.hpp` directly into your project and include it:

```cpp
#include "is_ai_agent.hpp"
```

### Disabling `<filesystem>`

Define `IS_AI_AGENT_NO_FILESYSTEM` before including the header (or pass `-DIS_AI_AGENT_NO_FILESYSTEM`) to omit `<filesystem>` entirely. In that mode, process filesystem marker checks return `false` while custom `with_file_exists(...)` predicates continue to work.

## Usage

```cpp
#include <iostream>
#include "is_ai_agent/is_ai_agent.hpp"

int main() {
    if (is_ai_agent::is_ai_agent()) {
        std::cout << "Running under an AI agent\n";
    }

    if (const auto agent = is_ai_agent::detect()) {
        std::cout << "Agent: " << agent->name
                  << " (" << is_ai_agent::to_string(agent->id) << ")\n"
                  << "Signal: " << is_ai_agent::describe_signal(agent->signal) << "\n";
        if (const auto scoped = agent->scoped_session_id()) {
            std::cout << "Session: " << *scoped << "\n";
        }
        if (const auto trace_id = agent->trace_id()) {
            std::cout << "Trace ID: " << *trace_id << "\n";
        }
    }
}
```

### Custom Environments, Diagnostics, and Scrubbing

```cpp
std::map<std::string, std::string> env = {
    {"CLAUDECODE", "1"},
    {"CLAUDE_CODE_SESSION_ID", "sess-123"},
    {"PATH", "/usr/bin"},
};

auto report = is_ai_agent::Detector::from_env(env).explain();
auto clean = is_ai_agent::scrub_env(env);
auto fake_cursor = is_ai_agent::impersonate_env(env, is_ai_agent::AgentId::Cursor);
```

## Building & Testing

```bash
cmake -S cpp -B build
cmake --build build
ctest --test-dir build --output-on-failure
```
