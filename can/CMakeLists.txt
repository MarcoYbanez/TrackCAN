cmake_minimum_required(VERSION 3.13)

# Host build of the shared TrackCAN library and its tests:
#   cmake -S can -B build/can_tests && cmake --build build/can_tests && ctest --test-dir build/can_tests --output-on-failure
#
# The firmware builds (Zephyr, Pico SDK) compile the same sources directly, see TRACKCAN_CORE_SOURCES.
project(trackcan_host C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

set(TRACKCAN_CORE_SOURCES
    ${CMAKE_CURRENT_LIST_DIR}/generated/trackcan.c
    ${CMAKE_CURRENT_LIST_DIR}/common/trackcan_core.c
)
# GPS/IMU schema helpers (TCAN-50). Host-only for now: no firmware build compiles them yet.
set(TRACKCAN_GPSIMU_SOURCES ${CMAKE_CURRENT_LIST_DIR}/common/trackcan_gpsimu.c ${CMAKE_CURRENT_LIST_DIR}/common/trackcan_imucal.c)
# Dash logic is hardware-independent, so it is built and tested on the host too.
set(TRACKCAN_DASH_SOURCES
    ${CMAKE_CURRENT_LIST_DIR}/dash.c
    ${CMAKE_CURRENT_LIST_DIR}/dash_port_stm32h7.c
)
set(TRACKCAN_INCLUDE_DIRS
    ${CMAKE_CURRENT_LIST_DIR}/generated
    ${CMAKE_CURRENT_LIST_DIR}/common
    ${CMAKE_CURRENT_LIST_DIR}
)

add_library(trackcan STATIC ${TRACKCAN_CORE_SOURCES} ${TRACKCAN_DASH_SOURCES} ${TRACKCAN_GPSIMU_SOURCES})
target_include_directories(trackcan PUBLIC ${TRACKCAN_INCLUDE_DIRS})
target_compile_options(trackcan PRIVATE -Wall -Wextra)
target_link_libraries(trackcan PUBLIC m) # IMU calibration (TCAN-48) uses sqrtf, atan2f

enable_testing()
add_executable(test_trackcan tests/test_trackcan.c)
target_link_libraries(test_trackcan PRIVATE trackcan)
target_compile_options(test_trackcan PRIVATE -Wall -Wextra)
add_test(NAME trackcan COMMAND test_trackcan)

add_executable(test_gpsimu tests/test_gpsimu.c)
target_link_libraries(test_gpsimu PRIVATE trackcan)
target_compile_options(test_gpsimu PRIVATE -Wall -Wextra)
add_test(NAME gpsimu COMMAND test_gpsimu)

# TCAN-47 time model (estimator, GNSS time base, receiver network clock, FIFO timestamps)
add_executable(test_timesync tests/test_timesync.c)
target_link_libraries(test_timesync PRIVATE trackcan)
target_compile_options(test_timesync PRIVATE -Wall -Wextra)
add_test(NAME timesync COMMAND test_timesync)

# TCAN-48 IMU calibration math (apply, mount rotation, bias estimator, record CRC)
add_executable(test_imucal tests/test_imucal.c)
target_link_libraries(test_imucal PRIVATE trackcan)
target_compile_options(test_imucal PRIVATE -Wall -Wextra)
add_test(NAME imucal COMMAND test_imucal)

# TCAN-57 Ethanol Node receive filter (pure constants + independent MCP matching model)
add_executable(test_ethanol_rx_filter tests/test_ethanol_rx_filter.c)
target_include_directories(test_ethanol_rx_filter PRIVATE ${CMAKE_CURRENT_LIST_DIR})
target_compile_options(test_ethanol_rx_filter PRIVATE -Wall -Wextra)
add_test(NAME ethanol_rx_filter COMMAND test_ethanol_rx_filter)

# TCAN-57 follow-up: Ethanol Node controller health rules (overflow latch, reset detection)
add_executable(test_ethanol_link tests/test_ethanol_link.c)
target_include_directories(test_ethanol_link PRIVATE ${CMAKE_CURRENT_LIST_DIR})
target_compile_options(test_ethanol_link PRIVATE -Wall -Wextra)
add_test(NAME ethanol_link COMMAND test_ethanol_link)
