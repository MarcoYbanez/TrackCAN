cmake_minimum_required(VERSION 3.13)

# Host tests for the DataLogger's SD logger logic:
#   cmake -S DataLogger_Node/tests -B build/datalogger_tests && cmake --build build/datalogger_tests && ctest --test-dir build/datalogger_tests --output-on-failure
project(datalogger_host C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

add_library(logger_core STATIC ${CMAKE_CURRENT_LIST_DIR}/../src/logger/logger_core.c)
target_include_directories(logger_core PUBLIC ${CMAKE_CURRENT_LIST_DIR}/../src/logger)
target_compile_options(logger_core PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)

enable_testing()
add_executable(test_logger_core test_logger_core.c)
target_link_libraries(test_logger_core PRIVATE logger_core)
target_compile_options(test_logger_core PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
target_link_options(test_logger_core PRIVATE -fsanitize=address,undefined)
add_test(NAME logger_core COMMAND test_logger_core)

# The USB log copy protocol (TCAN-21).
add_library(logger_xfer STATIC ${CMAKE_CURRENT_LIST_DIR}/../src/transfer/logger_xfer.c)
target_include_directories(logger_xfer PUBLIC ${CMAKE_CURRENT_LIST_DIR}/../src/transfer)
target_compile_options(logger_xfer PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
add_executable(test_logger_xfer transfer/test_logger_xfer.c)
target_link_libraries(test_logger_xfer PRIVATE logger_xfer)
target_compile_options(test_logger_xfer PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
target_link_options(test_logger_xfer PRIVATE -fsanitize=address,undefined)
add_test(NAME logger_xfer COMMAND test_logger_xfer)

# The daily and manual logging rules (TCAN-20).
add_library(logger_segments STATIC ${CMAKE_CURRENT_LIST_DIR}/../src/logger/logger_segments.c)
target_include_directories(logger_segments PUBLIC ${CMAKE_CURRENT_LIST_DIR}/../src/logger ${CMAKE_CURRENT_LIST_DIR}/../../can/generated)
target_compile_options(logger_segments PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
add_executable(test_logger_segments test_logger_segments.c)
target_link_libraries(test_logger_segments PRIVATE logger_segments logger_core)
target_compile_options(test_logger_segments PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
target_link_options(test_logger_segments PRIVATE -fsanitize=address,undefined)
add_test(NAME logger_segments COMMAND test_logger_segments)

# GPS/IMU schema end to end through the logger's CSV and daily rules (TCAN-50). Host only.
add_library(trackcan_gpsimu STATIC
	${CMAKE_CURRENT_LIST_DIR}/../../can/generated/trackcan.c
	${CMAKE_CURRENT_LIST_DIR}/../../can/common/trackcan_core.c
	${CMAKE_CURRENT_LIST_DIR}/../../can/common/trackcan_gpsimu.c)
target_include_directories(trackcan_gpsimu PUBLIC ${CMAKE_CURRENT_LIST_DIR}/../../can/generated ${CMAKE_CURRENT_LIST_DIR}/../../can/common)
target_compile_options(trackcan_gpsimu PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
add_executable(test_logger_gpsimu test_logger_gpsimu.c)
target_link_libraries(test_logger_gpsimu PRIVATE trackcan_gpsimu logger_segments logger_core)
target_compile_options(test_logger_gpsimu PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
target_link_options(test_logger_gpsimu PRIVATE -fsanitize=address,undefined)
add_test(NAME logger_gpsimu COMMAND test_logger_gpsimu)

# GPS/IMU log records, epoch-aware daily thinning (TCAN-51). Host only.
add_library(logger_records STATIC ${CMAKE_CURRENT_LIST_DIR}/../src/logger/logger_records.c)
target_include_directories(logger_records PUBLIC ${CMAKE_CURRENT_LIST_DIR}/../src/logger)
target_link_libraries(logger_records PUBLIC trackcan_gpsimu)
target_compile_options(logger_records PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
add_executable(test_logger_records test_logger_records.c)
target_link_libraries(test_logger_records PRIVATE logger_records trackcan_gpsimu logger_segments logger_core)
target_compile_options(test_logger_records PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
target_link_options(test_logger_records PRIVATE -fsanitize=address,undefined)
add_test(NAME logger_records COMMAND test_logger_records)

# Rev B dash-lamp inputs: polarity, debounce, lights bit order (TCAN-8). Host only.
add_library(lamp_inputs STATIC ${CMAKE_CURRENT_LIST_DIR}/../src/lamps/lamp_inputs.c)
target_include_directories(lamp_inputs PUBLIC ${CMAKE_CURRENT_LIST_DIR}/../src/lamps)
target_compile_options(lamp_inputs PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
add_executable(test_lamp_inputs test_lamp_inputs.c)
target_link_libraries(test_lamp_inputs PRIVATE lamp_inputs)
target_compile_options(test_lamp_inputs PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
target_link_options(test_lamp_inputs PRIVATE -fsanitize=address,undefined)
add_test(NAME lamp_inputs COMMAND test_lamp_inputs)

# GPS/IMU firmware layer (TCAN-49): UBX parser, ISM330DHCX driver, GPT2 capture, rings. Host only, hardware behind small interfaces.
set(GPSIMU_SRC ${CMAKE_CURRENT_LIST_DIR}/../src/gpsimu)
add_library(gpsimu_fw STATIC
	${GPSIMU_SRC}/spsc_ring.c
	${GPSIMU_SRC}/gnss_ubx.c
	${GPSIMU_SRC}/gnss_pipe.c
	${GPSIMU_SRC}/imu_ism330.c
	${GPSIMU_SRC}/gpt_capture.c)
target_include_directories(gpsimu_fw PUBLIC ${GPSIMU_SRC})
target_link_libraries(gpsimu_fw PUBLIC trackcan_gpsimu)
target_compile_options(gpsimu_fw PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
# Output side (TCAN-49): pairing, processed IMU, records, CAN frames, time sync. Host only.
add_library(gpsimu_out STATIC ${GPSIMU_SRC}/gpsimu_out.c)
target_include_directories(gpsimu_out PUBLIC ${GPSIMU_SRC} ${CMAKE_CURRENT_LIST_DIR}/../src/logger)
target_link_libraries(gpsimu_out PUBLIC gpsimu_fw logger_records trackcan_gpsimu)
target_compile_options(gpsimu_out PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
foreach(t test_gnss_ubx test_imu_ism330 test_capture_pipe test_gpsimu_out)
	if(EXISTS ${CMAKE_CURRENT_LIST_DIR}/gpsimu/${t}.c)
		add_executable(${t} gpsimu/${t}.c)
		target_link_libraries(${t} PRIVATE gpsimu_out gpsimu_fw)
		target_compile_options(${t} PRIVATE -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=undefined)
		target_link_options(${t} PRIVATE -fsanitize=address,undefined)
		add_test(NAME ${t} COMMAND ${t})
	endif()
endforeach()

# A whole log written through the real line format (with forced record drops) must pass the repository's own checker and exporter (TCAN-49 output side).
find_package(Python3 COMPONENTS Interpreter)
if(Python3_FOUND)
	set(GL ${CMAKE_CURRENT_BINARY_DIR}/gpsimu_out_log)
	add_test(NAME gpsimu_out_log_check COMMAND sh -c
		"mkdir -p ${GL} && $<TARGET_FILE:test_gpsimu_out> --write-log ${GL}/LOG0001.CSV && ${Python3_EXECUTABLE} -I ${CMAKE_CURRENT_LIST_DIR}/../../scripts/check_datalogger_log.py ${GL}/LOG0001.CSV && ${Python3_EXECUTABLE} -I ${CMAKE_CURRENT_LIST_DIR}/../../scripts/export_gpsimu_log.py ${GL}/out ${GL}/LOG0001.CSV")
endif()
