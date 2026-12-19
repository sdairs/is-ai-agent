cmake_minimum_required(VERSION 3.16)

if(NOT DEFINED IS_AI_AGENT_MASTER_PROJECT)
    if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
        set(IS_AI_AGENT_MASTER_PROJECT ON)
    else()
        set(IS_AI_AGENT_MASTER_PROJECT OFF)
    endif()
endif()

if(NOT PROJECT_NAME STREQUAL "is_ai_agent")
    project(is_ai_agent VERSION 0.10.0 LANGUAGES CXX)
endif()

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)

option(IS_AI_AGENT_BUILD_TESTS "Build is_ai_agent C++ unit tests" ${IS_AI_AGENT_MASTER_PROJECT})
option(IS_AI_AGENT_INSTALL "Generate install target for is_ai_agent" ${IS_AI_AGENT_MASTER_PROJECT})

add_library(is_ai_agent INTERFACE)
add_library(is_ai_agent::is_ai_agent ALIAS is_ai_agent)

target_compile_features(is_ai_agent INTERFACE cxx_std_17)
target_include_directories(is_ai_agent
    INTERFACE
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
        $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)

if(IS_AI_AGENT_INSTALL)
    install(
        TARGETS is_ai_agent
        EXPORT is_ai_agentTargets
    )
    install(
        DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/include/is_ai_agent"
        DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}"
    )
    install(
        EXPORT is_ai_agentTargets
        FILE is_ai_agentTargets.cmake
        NAMESPACE is_ai_agent::
        DESTINATION "${CMAKE_INSTALL_LIBDIR}/cmake/is_ai_agent"
    )
    configure_package_config_file(
        "${CMAKE_CURRENT_SOURCE_DIR}/cmake/is_ai_agentConfig.cmake.in"
        "${CMAKE_CURRENT_BINARY_DIR}/is_ai_agentConfig.cmake"
        INSTALL_DESTINATION "${CMAKE_INSTALL_LIBDIR}/cmake/is_ai_agent"
    )
    write_basic_package_version_file(
        "${CMAKE_CURRENT_BINARY_DIR}/is_ai_agentConfigVersion.cmake"
        VERSION "${PROJECT_VERSION}"
        COMPATIBILITY SameMajorVersion
        ARCH_INDEPENDENT
    )
    install(
        FILES
            "${CMAKE_CURRENT_BINARY_DIR}/is_ai_agentConfig.cmake"
            "${CMAKE_CURRENT_BINARY_DIR}/is_ai_agentConfigVersion.cmake"
        DESTINATION "${CMAKE_INSTALL_LIBDIR}/cmake/is_ai_agent"
    )
endif()

if(IS_AI_AGENT_BUILD_TESTS)
    enable_testing()

    function(is_ai_agent_apply_strict_warnings target_name)
        if(MSVC)
            target_compile_options(${target_name} PRIVATE /W4 /WX)
        else()
            target_compile_options(${target_name} PRIVATE -Wall -Wextra -Wpedantic -Werror)
        endif()
    endfunction()

    # 1. Multi-header test suite (multi-TU for ODR verification)
    add_executable(is_ai_agent_test_detect tests/test_detect.cpp tests/test_odr.cpp)
    target_link_libraries(is_ai_agent_test_detect PRIVATE is_ai_agent::is_ai_agent)
    set_target_properties(is_ai_agent_test_detect PROPERTIES CXX_EXTENSIONS OFF)
    is_ai_agent_apply_strict_warnings(is_ai_agent_test_detect)
    add_test(NAME is_ai_agent.multi_header COMMAND is_ai_agent_test_detect)

    # 2. Amalgamated single-header test suite (multi-TU for ODR verification)
    add_executable(is_ai_agent_test_single_header tests/test_detect.cpp tests/test_odr.cpp)
    target_compile_features(is_ai_agent_test_single_header PRIVATE cxx_std_17)
    target_compile_definitions(is_ai_agent_test_single_header PRIVATE IS_AI_AGENT_USE_SINGLE_HEADER)
    target_include_directories(is_ai_agent_test_single_header PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/single_include")
    set_target_properties(is_ai_agent_test_single_header PROPERTIES CXX_EXTENSIONS OFF)
    is_ai_agent_apply_strict_warnings(is_ai_agent_test_single_header)
    add_test(NAME is_ai_agent.single_header COMMAND is_ai_agent_test_single_header)

    # 3. Multi-header with IS_AI_AGENT_NO_FILESYSTEM
    add_executable(is_ai_agent_test_no_filesystem tests/test_detect.cpp tests/test_odr.cpp)
    target_link_libraries(is_ai_agent_test_no_filesystem PRIVATE is_ai_agent::is_ai_agent)
    target_compile_definitions(is_ai_agent_test_no_filesystem PRIVATE IS_AI_AGENT_NO_FILESYSTEM)
    set_target_properties(is_ai_agent_test_no_filesystem PROPERTIES CXX_EXTENSIONS OFF)
    is_ai_agent_apply_strict_warnings(is_ai_agent_test_no_filesystem)
    add_test(NAME is_ai_agent.no_filesystem COMMAND is_ai_agent_test_no_filesystem)

    # 4. Single-header with IS_AI_AGENT_NO_FILESYSTEM
    add_executable(is_ai_agent_test_single_no_fs tests/test_detect.cpp tests/test_odr.cpp)
    target_compile_features(is_ai_agent_test_single_no_fs PRIVATE cxx_std_17)
    target_compile_definitions(is_ai_agent_test_single_no_fs PRIVATE IS_AI_AGENT_USE_SINGLE_HEADER IS_AI_AGENT_NO_FILESYSTEM)
    target_include_directories(is_ai_agent_test_single_no_fs PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/single_include")
    set_target_properties(is_ai_agent_test_single_no_fs PROPERTIES CXX_EXTENSIONS OFF)
    is_ai_agent_apply_strict_warnings(is_ai_agent_test_single_no_fs)
    add_test(NAME is_ai_agent.single_header_no_filesystem COMMAND is_ai_agent_test_single_no_fs)

    # 5. Conformance driver binary
    add_executable(is_ai_agent_conformance_driver tests/conformance_driver.cpp)
    target_link_libraries(is_ai_agent_conformance_driver PRIVATE is_ai_agent::is_ai_agent)
    set_target_properties(is_ai_agent_conformance_driver PROPERTIES CXX_EXTENSIONS OFF)
    is_ai_agent_apply_strict_warnings(is_ai_agent_conformance_driver)
endif()
