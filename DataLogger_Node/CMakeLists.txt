cmake_minimum_required(VERSION 3.20.0)

# The GPS/IMU layer (TCAN-49): GNSS on LPUART8, ISM330DHCX on LPSPI3, GPT2 capture. OFF by default: nothing in it has run on hardware.
# (CONFIG_UART_INTERRUPT_DRIVEN, which it needs, is already on in this board's configuration.)
option(DATALOGGER_GPSIMU "Build the GPS/IMU layer (untested on hardware)" OFF)
option(DATALOGGER_GPSIMU_BENCH "GPS/IMU bench: print one status line per second and drain the rings" OFF)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(solo_blink)

# Shared TrackCAN library (also used by the other Nodes). The root CMakeLists passes
# TRACKCAN_PATH; fall back to the parent directory for standalone builds.
if(NOT DEFINED TRACKCAN_PATH)
	set(TRACKCAN_PATH ${CMAKE_CURRENT_LIST_DIR}/..)
endif()

# The SD card logger. -DDATALOGGER_SD=OFF builds the firmware without it (and the Kconfig for it is switched off by the
# script), to tell a problem in the logger from a problem in the rest of the firmware.
option(DATALOGGER_SD "Build the SD card logger" ON)

# The TrackCAN node logic. -DDATALOGGER_CAN=OFF builds the original bring-up scaffold without it (with CONFIG_CAN=n), a control for
# telling a problem in the CAN driver from a problem elsewhere.
option(DATALOGGER_CAN "Build the TrackCAN CAN logic" ON)
# Bench only: the CAN controller runs in internal loopback, so a lone Node produces steady traffic. The log says so (a NOTE line).
option(DATALOGGER_CAN_LOOPBACK "CAN controller in loopback (bench)" OFF)

target_sources(app PRIVATE
	src/main.c
	src/bootloader/bootloader_control.c
	src/bootloader/bootloader_request.c
	src/logger/logger_segments.c
)
if(DATALOGGER_CAN)
	target_compile_definitions(app PRIVATE DATALOGGER_CAN_ON=1)
	target_sources(app PRIVATE
		${TRACKCAN_PATH}/can/datalogger.c
		src/lamps/lamp_inputs.c
		src/lamps/lamp_gpio.c
		${TRACKCAN_PATH}/can/common/trackcan_core.c
		${TRACKCAN_PATH}/can/generated/trackcan.c
	)
else()
	message(STATUS "DataLogger: built WITHOUT the CAN logic")
endif()
target_include_directories(app PRIVATE
	src/logger
	src/transfer
	src/bootloader
	src/lamps
	src/gpsimu
	${TRACKCAN_PATH}/can
	${TRACKCAN_PATH}/can/common
	${TRACKCAN_PATH}/can/generated
)

if(DATALOGGER_GPSIMU)
	target_sources(app PRIVATE
		src/gpsimu/gpsimu_zephyr.c
		src/gpsimu/spsc_ring.c
		src/gpsimu/gnss_ubx.c
		src/gpsimu/gnss_pipe.c
		src/gpsimu/imu_ism330.c
		src/gpsimu/gpt_capture.c
		src/gpsimu/gpsimu_out.c
		src/logger/logger_records.c
		${TRACKCAN_PATH}/can/common/trackcan_gpsimu.c
	)
	if(NOT DATALOGGER_CAN)
		target_sources(app PRIVATE
			${TRACKCAN_PATH}/can/common/trackcan_core.c
			${TRACKCAN_PATH}/can/generated/trackcan.c
		)
	endif()
	# THE IMU range (TCAN-49): accel 2, 4, 8 or 16 g; gyro 125, 250, 500, 1000 or 2000 dps (4000 is refused: the CAN schema stops at 3276.7).
	set(DATALOGGER_IMU_ACCEL_FS_G 16 CACHE STRING "IMU accelerometer range in g (2, 4, 8, 16)")
	set(DATALOGGER_IMU_GYRO_FS_DPS 2000 CACHE STRING "IMU gyroscope range in dps (125, 250, 500, 1000, 2000)")
	target_compile_definitions(app PRIVATE DATALOGGER_GPSIMU=1 DATALOGGER_IMU_ACCEL_FS_G=${DATALOGGER_IMU_ACCEL_FS_G} DATALOGGER_IMU_GYRO_FS_DPS=${DATALOGGER_IMU_GYRO_FS_DPS})
	if(DATALOGGER_GPSIMU_BENCH)
		target_compile_definitions(app PRIVATE DATALOGGER_GPSIMU_BENCH=1)
	endif()
endif()

if(DATALOGGER_CAN_LOOPBACK)
	target_compile_definitions(app PRIVATE DATALOGGER_CAN_LOOPBACK=1)
endif()
# Bench only: a rising-rate frame generator into the SD logger queue, to find where frames start to drop.
option(DATALOGGER_SD_BENCH_CUTTEST "SD logger: console timestamp every 100 ms (bench, measures what a power cut loses)" OFF)
if(DATALOGGER_SD_BENCH_CUTTEST)
	target_compile_definitions(app PRIVATE DATALOGGER_SD_BENCH_CUTTEST=1)
endif()
option(DATALOGGER_SD_BENCH_FLOOD "SD logger flood generator (bench)" OFF)
if(DATALOGGER_SD_BENCH_FLOOD)
	target_compile_definitions(app PRIVATE DATALOGGER_SD_BENCH_FLOOD=1)
endif()

# New log file every N seconds or N KB, whichever comes first (0 = no limit). The defaults are the real values; the bench builds shorten them.
set(DATALOGGER_SD_ROTATE_SECONDS 600 CACHE STRING "Seconds before a new log file (0 = no limit)")
set(DATALOGGER_SD_ROTATE_KB 30720 CACHE STRING "KB before a new log file (0 = no limit)")
set(DATALOGGER_SD_BENCH_FLOOD_STEP_MS 20000 CACHE STRING "Bench only: how long each flood rate step lasts (ms)")
set(DATALOGGER_SD_TEST_FAIL_ROLL 0 CACHE STRING "Bench only: the N-th rollover fails to open its file (0 = never)")
# Daily and high-res logging (TCAN-20): each family's ring space, the high-res time limit, and the daily rotation. START_MANUAL is a bench setting.
set(DATALOGGER_SD_DAILY_QUOTA_MB 4096 CACHE STRING "Space the daily files may use before the oldest is deleted (MB)")
set(DATALOGGER_SD_MANUAL_QUOTA_MB 8192 CACHE STRING "Space the high-res files may use before the oldest is deleted (MB)")
set(DATALOGGER_SD_MANUAL_MAX_SECONDS 600 CACHE STRING "High-res logging stops by itself after this long (0 = never)")
set(DATALOGGER_SD_DAILY_ROTATE_SECONDS 3600 CACHE STRING "Seconds before a new daily file")
set(DATALOGGER_SD_START_MANUAL 0 CACHE STRING "Bench only: start in high-res mode (1)")
target_compile_definitions(app PRIVATE
	DATALOGGER_SD_ROTATE_SECONDS=${DATALOGGER_SD_ROTATE_SECONDS}
	DATALOGGER_SD_ROTATE_KB=${DATALOGGER_SD_ROTATE_KB}
	DATALOGGER_SD_TEST_FAIL_ROLL=${DATALOGGER_SD_TEST_FAIL_ROLL}
	DATALOGGER_SD_BENCH_FLOOD_STEP_MS=${DATALOGGER_SD_BENCH_FLOOD_STEP_MS}
	DATALOGGER_SD_DAILY_QUOTA_MB=${DATALOGGER_SD_DAILY_QUOTA_MB}
	DATALOGGER_SD_MANUAL_QUOTA_MB=${DATALOGGER_SD_MANUAL_QUOTA_MB}
	DATALOGGER_SD_MANUAL_MAX_SECONDS=${DATALOGGER_SD_MANUAL_MAX_SECONDS}
	DATALOGGER_SD_DAILY_ROTATE_SECONDS=${DATALOGGER_SD_DAILY_ROTATE_SECONDS}
	DATALOGGER_SD_START_MANUAL=${DATALOGGER_SD_START_MANUAL})
# Bench only: a button played on the bus (needs the CAN loopback).
option(DATALOGGER_CAN_BENCH_BUTTON "Play a logging button on the bus (bench, needs loopback)" OFF)
if(DATALOGGER_CAN_BENCH_BUTTON)
	target_compile_definitions(app PRIVATE DATALOGGER_CAN_BENCH_BUTTON=1)
endif()

if(DATALOGGER_SD)
	target_sources(app PRIVATE
		src/logger/logger_core.c
		src/logger/sd_logger.c
		src/transfer/logger_xfer.c
		src/transfer/usb_transfer.c
	)
else()
	target_compile_definitions(app PRIVATE DATALOGGER_NO_SD=1)
	message(STATUS "DataLogger: built WITHOUT the SD logger")
endif()
