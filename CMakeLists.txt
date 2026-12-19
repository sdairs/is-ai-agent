cmake_minimum_required(VERSION 3.16)
project(is_ai_agent VERSION 0.10.0 LANGUAGES CXX)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    set(IS_AI_AGENT_MASTER_PROJECT ON)
else()
    set(IS_AI_AGENT_MASTER_PROJECT OFF)
endif()

option(IS_AI_AGENT_BUILD_TESTS "Build is_ai_agent C++ unit tests" ${IS_AI_AGENT_MASTER_PROJECT})

if(IS_AI_AGENT_BUILD_TESTS)
    enable_testing()
endif()

add_subdirectory(cpp)
