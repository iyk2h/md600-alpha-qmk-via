/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* These bytes belonged to the stock LEFT application. The new left linker
 * explicitly excludes them. They are not an inferred free factory sector. */
#define ALPHA_EEPROM_FLASH_START 0x0000DC00u
#define ALPHA_EEPROM_FLASH_END   0x0000F000u /* exclusive */
#define ALPHA_EEPROM_PAGE_SIZE   512u
#define ALPHA_EEPROM_BANK_SIZE   2560u
#define ALPHA_EEPROM_SIZE        2048u
#define ALPHA_EEPROM_HEADER_SIZE 32u

enum alpha_eeprom_error {
    ALPHA_EEPROM_ERROR_NONE = 0,
    ALPHA_EEPROM_ERROR_GEOMETRY = 1,
    ALPHA_EEPROM_ERROR_PROTECTED = 2,
    ALPHA_EEPROM_ERROR_CLOCK = 3,
    ALPHA_EEPROM_ERROR_BOUNDS = 4,
    ALPHA_EEPROM_ERROR_BUSY = 5,
    ALPHA_EEPROM_ERROR_ERASE = 6,
    ALPHA_EEPROM_ERROR_PROGRAM = 7,
    ALPHA_EEPROM_ERROR_VERIFY = 8,
    ALPHA_EEPROM_ERROR_NOT_READY = 9,
    ALPHA_EEPROM_ERROR_READ = 10
};

/* The backend must enforce the same address bounds independently. */
typedef struct {
    void *context;
    bool (*read)(void *, uint32_t address, void *destination, size_t length);
    bool (*erase_page)(void *, uint32_t address);
    bool (*program_word)(void *, uint32_t address, uint32_t value);
} alpha_eeprom_io_t;

typedef struct {
    alpha_eeprom_io_t io;
    uint8_t bytes[ALPHA_EEPROM_SIZE];
    uint32_t generation;
    uint32_t commits;
    int8_t active_bank;
    uint8_t error;
    bool dirty;
    bool ready;
} alpha_eeprom_journal_t;

bool alpha_eeprom_journal_init(alpha_eeprom_journal_t *journal, alpha_eeprom_io_t io);
bool alpha_eeprom_journal_read(const alpha_eeprom_journal_t *journal, size_t offset, void *data, size_t length);
bool alpha_eeprom_journal_write(alpha_eeprom_journal_t *journal, size_t offset, const void *data, size_t length);
void alpha_eeprom_journal_clear(alpha_eeprom_journal_t *journal);
bool alpha_eeprom_journal_flush(alpha_eeprom_journal_t *journal);
