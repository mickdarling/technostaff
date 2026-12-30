# Builds ring_node.uf2 for the XIAO RP2040. Needs the Pico SDK (PICO_SDK_PATH), arm-none-eabi-gcc, and ST's
# "VL53L5CX ULD" driver (STSW-IMG023) unpacked so that ULD/inc/vl53l5cx_api.h exists:
#
#   cmake -B build -DULD=/path/to/VL53L5CX_ULD_API && cmake --build build
cmake_minimum_required(VERSION 3.13)
include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)
set(PICO_BOARD seeed_xiao_rp2040)
project(ring_node C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()

if(NOT EXISTS "${ULD}/inc/vl53l5cx_api.h")
  message(FATAL_ERROR "Set ULD to the folder of ST's VL53L5CX driver")
endif()

add_executable(ring_node port.c platform.c ../ring.c ../../interlock_mcu/link.c ${ULD}/src/vl53l5cx_api.c)
target_include_directories(ring_node PRIVATE ${CMAKE_CURRENT_LIST_DIR} ${ULD}/inc)
target_link_libraries(ring_node pico_stdlib pico_multicore hardware_clocks hardware_i2c hardware_pio hardware_pwm
                      hardware_spi hardware_uart hardware_watchdog)
pico_enable_stdio_usb(ring_node 0)
pico_enable_stdio_uart(ring_node 0)
pico_add_extra_outputs(ring_node)
