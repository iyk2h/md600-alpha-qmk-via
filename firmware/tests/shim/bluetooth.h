#pragma once
#include "quantum.h"
void bluetooth_init(void);
void bluetooth_task(void);
bool bluetooth_is_connected(void);
void bluetooth_send_keyboard(report_keyboard_t *report);
void bluetooth_send_consumer(uint16_t usage);
void bluetooth_send_system(uint16_t usage);
