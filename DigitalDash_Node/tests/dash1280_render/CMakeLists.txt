cmake_minimum_required(VERSION 3.13)
# Host render of the two 1280x480 layouts (TCAN-76) with the real LVGL.
#   cmake -S DigitalDash_Node/tests/dash1280_render -B build/dash1280 && cmake --build build/dash1280
#   build/dash1280/dash1280_render <dir> && python3 DigitalDash_Node/tests/dash1280_render/ppm2png.py <dir>/*.ppm
#   -DDASH1280_BLUE=ON selects the blue layout (selected-normal.png shows which one the build picked).
project(dash1280_render C)
set(LVGL_DIR "/opt/toolchains/zephyr_support/modules/lib/gui/lvgl" CACHE PATH "LVGL 9.5 source (same one Zephyr builds)")
set(ROOT ${CMAKE_CURRENT_LIST_DIR}/../../..)
set(UI ${ROOT}/UI/DigitalDash_1280x480)
file(GLOB_RECURSE LVGL_SRC ${LVGL_DIR}/src/*.c)
file(GLOB UI_SRC ${UI}/*.c ${UI}/fonts/*.c)
add_executable(dash1280_render render.c ${ROOT}/DigitalDash_Node/shared/dash_view.c ${UI_SRC} ${LVGL_SRC})
target_compile_definitions(dash1280_render PRIVATE LV_CONF_INCLUDE_SIMPLE LV_CONF_PATH="${CMAKE_CURRENT_LIST_DIR}/lv_conf.h")
target_include_directories(dash1280_render PRIVATE ${CMAKE_CURRENT_LIST_DIR} ${LVGL_DIR} ${UI}
    ${ROOT}/DigitalDash_Node/shared ${ROOT}/DigitalDash_Node/m7/shim ${ROOT}/can ${ROOT}/can/common ${ROOT}/can/generated)
option(DASH1280_BLUE "Select the blue layout instead of the S2000 one" OFF)
if(DASH1280_BLUE)
    target_compile_definitions(dash1280_render PRIVATE DASH1280_BLUE)
endif()
target_compile_options(dash1280_render PRIVATE -O1 -w)
target_link_libraries(dash1280_render m)
