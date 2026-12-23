cmake_minimum_required(VERSION 3.20.0)

# Which screen. Default: the board's own 4.3" 480x272 LCD.
#   -DDASH_1280=ON         the 8.8" 1280x480 panel on the LCD adapter, S2000 style
#   -DDASH1280_BLUE=ON     with one of the 1280 builds: the blue screen instead
#   -DDASH_SPEED_TEST=ON   bench, unmodified board, no panel: can the board feed 1280x480 in time?
option(DASH_1280 "Build for the 1280x480 panel on the LCD adapter")
option(DASH1280_BLUE "Blue 1280x480 screen instead of the S2000 one")
option(DASH_SPEED_TEST "Bench: 1280x480 speed test on the unmodified board")
if(DASH_1280 AND DASH_SPEED_TEST)
    message(FATAL_ERROR "DASH_1280 drives the adapter's pins, DASH_SPEED_TEST is for a board without it: pick one")
endif()
if(DASH_1280 OR DASH_SPEED_TEST)
    list(APPEND EXTRA_CONF_FILE ${CMAKE_CURRENT_LIST_DIR}/panel_1280x480.conf)
    list(APPEND EXTRA_DTC_OVERLAY_FILE ${CMAKE_CURRENT_LIST_DIR}/panel_1280x480.overlay)
    if(DASH_SPEED_TEST)
        list(APPEND EXTRA_DTC_OVERLAY_FILE ${CMAKE_CURRENT_LIST_DIR}/panel_speed_test.overlay)
    else()
        list(APPEND EXTRA_DTC_OVERLAY_FILE ${CMAKE_CURRENT_LIST_DIR}/panel_adapter.overlay)
    endif()
elseif(DASH1280_BLUE)
    message(FATAL_ERROR "DASH1280_BLUE needs DASH_1280 or DASH_SPEED_TEST")
endif()

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(dash_m7)

# TRACKCAN_PATH is the repository root.
if(NOT DEFINED TRACKCAN_PATH)
    set(TRACKCAN_PATH ${CMAKE_CURRENT_LIST_DIR}/../..)
endif()

target_sources(app PRIVATE
    src/main.c
    ../shared/dash_shared.c
    ../shared/dash_view.c
    ../shared/dash_health.c
    ../common/dash_watchdog.c
)

if(DASH_1280 OR DASH_SPEED_TEST)
    set(UI_DIR ${TRACKCAN_PATH}/UI/DigitalDash_1280x480)
    file(GLOB UI_SRC ${UI_DIR}/*.c ${UI_DIR}/fonts/*.c)
    target_sources(app PRIVATE ${UI_SRC} src/screen_1280x480.c)
    target_include_directories(app PRIVATE ${UI_DIR})
    target_compile_definitions(app PRIVATE DASH_1280)
    if(DASH1280_BLUE)
        target_compile_definitions(app PRIVATE DASH1280_BLUE)
    endif()
    if(DASH_SPEED_TEST)
        target_sources(app PRIVATE src/panel_speed_test.c)
        target_compile_definitions(app PRIVATE DASH_SPEED_TEST)
    else()
        target_sources(app PRIVATE src/panel_power.c)
    endif()
else()
    # The SquareLine export (images, fonts, screen). Re-export over it and rebuild: nothing here is hand-edited.
    set(UI_DIR ${TRACKCAN_PATH}/UI/DigitalDash_480x272/lvgl9_export)
    file(GLOB UI_SRC ${UI_DIR}/*.c ${UI_DIR}/screens/*.c ${UI_DIR}/components/*.c
         ${UI_DIR}/images/*.c ${UI_DIR}/fonts/*.c)
    target_sources(app PRIVATE ${UI_SRC} src/screen_480x272.c src/dash_eth_box.c
        ../shared/dash_geometry.c ../shared/dash_render.c)
    target_include_directories(app PRIVATE ${UI_DIR} ${CMAKE_CURRENT_LIST_DIR}/shim)
endif()
target_include_directories(app PRIVATE
    ../shared
    ../common
    ${TRACKCAN_PATH}/can
    ${TRACKCAN_PATH}/can/common
    ${TRACKCAN_PATH}/can/generated
)

# Test hook: hang this core on purpose after N ms so the watchdog can be measured on the bench. Never set in a car build.
if(DEFINED DASH_TEST_HANG_AFTER_MS)
    target_compile_definitions(app PRIVATE DASH_TEST_HANG_AFTER_MS=${DASH_TEST_HANG_AFTER_MS})
    message(WARNING "Dash M7: TEST BUILD, hangs after ${DASH_TEST_HANG_AFTER_MS} ms")
endif()
