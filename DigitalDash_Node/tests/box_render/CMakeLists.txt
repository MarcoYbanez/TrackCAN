cmake_minimum_required(VERSION 3.13)
# Host render of the Dash ethanol box with the real LVGL, the real SquareLine screen and the real box code.
#   cmake -S DigitalDash_Node/tests/box_render -B build/box_render -DLVGL_DIR=/path/to/lvgl && cmake --build build/box_render
#   build/box_render/box_render docs/images/raw
project(box_render C)
set(LVGL_DIR "/opt/toolchains/zephyr_support/modules/lib/gui/lvgl" CACHE PATH "LVGL 9.5 source (same one Zephyr builds)")
set(ROOT ${CMAKE_CURRENT_LIST_DIR}/../../..)
set(UI ${ROOT}/UI/DigitalDash_480x272/lvgl9_export)
file(GLOB_RECURSE LVGL_SRC ${LVGL_DIR}/src/*.c)
file(GLOB UI_SRC ${UI}/*.c ${UI}/screens/*.c ${UI}/components/*.c ${UI}/images/*.c ${UI}/fonts/*.c)
add_executable(box_render box_render.c ${ROOT}/DigitalDash_Node/m7/src/dash_eth_box.c
    ${ROOT}/DigitalDash_Node/shared/dash_view.c ${LVGL_SRC} ${UI_SRC})
target_compile_definitions(box_render PRIVATE LV_CONF_INCLUDE_SIMPLE LV_CONF_PATH="${CMAKE_CURRENT_LIST_DIR}/lv_conf.h")
target_include_directories(box_render PRIVATE ${CMAKE_CURRENT_LIST_DIR} ${LVGL_DIR} ${UI}
    ${ROOT}/DigitalDash_Node/shared ${ROOT}/DigitalDash_Node/m7/src ${ROOT}/DigitalDash_Node/m7/shim
    ${ROOT}/can ${ROOT}/can/common ${ROOT}/can/generated)
target_compile_options(box_render PRIVATE -O1 -w)
