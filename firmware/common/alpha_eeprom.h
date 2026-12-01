/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include "alpha_eeprom_journal.h"

#define ALPHA_EEPROM_STATUS_READY 0x01u
#define ALPHA_EEPROM_STATUS_DIRTY 0x02u
#define ALPHA_EEPROM_STATUS_VALID 0x04u
#define ALPHA_EEPROM_STATUS_ERROR 0x80u

/* Left master only. The matrix task services deferred commits. */
void alpha_eeprom_task(void);
bool alpha_eeprom_flush(void);
uint8_t alpha_eeprom_get_status(void);
uint8_t alpha_eeprom_get_error(void);
uint32_t alpha_eeprom_get_commits(void);
