#pragma once
#include <stdint.h>
#include <stdbool.h>
typedef struct { uint8_t mods, reserved, keys[6]; } report_keyboard_t;
uint32_t timer_read32(void);
