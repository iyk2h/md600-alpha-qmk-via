/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_eeprom_journal.h"
#include <string.h>

#define JOURNAL_MAGIC  0x564E4C41u /* ALNV */
#define JOURNAL_SCHEMA 1u
#define JOURNAL_SALT   0x52352048u
#define JOURNAL_COMMIT 0x54494D43u /* CMIT */

_Static_assert(ALPHA_EEPROM_FLASH_END - ALPHA_EEPROM_FLASH_START == 2 * ALPHA_EEPROM_BANK_SIZE, "two banks required");
_Static_assert(ALPHA_EEPROM_BANK_SIZE % ALPHA_EEPROM_PAGE_SIZE == 0, "banks must align to pages");
_Static_assert(ALPHA_EEPROM_HEADER_SIZE + ALPHA_EEPROM_SIZE <= ALPHA_EEPROM_BANK_SIZE, "snapshot must fit");

static uint32_t load32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static void store32(uint8_t *p, uint32_t value) {
    for (unsigned i = 0; i < 4; i++) p[i] = (uint8_t)(value >> (8 * i));
}

static uint32_t crc_update(uint32_t crc, const uint8_t *data, size_t length) {
    while (length--) {
        crc ^= *data++;
        for (unsigned bit = 0; bit < 8; bit++) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return crc;
}

static uint32_t bank_address(unsigned bank) {
    return ALPHA_EEPROM_FLASH_START + bank * ALPHA_EEPROM_BANK_SIZE;
}

/* A commit marker is written only after every other word is read back. */
static bool valid_bank(alpha_eeprom_journal_t *j, unsigned bank, bool committed, uint32_t *generation) {
    uint8_t header[ALPHA_EEPROM_HEADER_SIZE];
    if (!j->io.read(j->io.context, bank_address(bank), header, sizeof header)) return false;
    if (load32(header) != JOURNAL_MAGIC || load32(header + 4) != JOURNAL_SCHEMA ||
        load32(header + 12) != ALPHA_EEPROM_SIZE || load32(header + 24) != JOURNAL_SALT ||
        load32(header + 28) != (committed ? JOURNAL_COMMIT : UINT32_MAX) ||
        load32(header + 20) != ~load32(header + 16)) return false;
    uint32_t crc = crc_update(UINT32_MAX, header, 16);
    uint8_t block[32];
    for (unsigned offset = 0; offset < ALPHA_EEPROM_SIZE; offset += sizeof block) {
        if (!j->io.read(j->io.context, bank_address(bank) + ALPHA_EEPROM_HEADER_SIZE + offset, block, sizeof block)) return false;
        crc = crc_update(crc, block, sizeof block);
    }
    if (~crc != load32(header + 16)) return false;
    *generation = load32(header + 8);
    return true;
}

bool alpha_eeprom_journal_init(alpha_eeprom_journal_t *j, alpha_eeprom_io_t io) {
    memset(j, 0, sizeof *j);
    memset(j->bytes, 0xFF, sizeof j->bytes);
    j->active_bank = -1;
    j->io = io;
    if (!io.read || !io.erase_page || !io.program_word) {
        j->error = ALPHA_EEPROM_ERROR_NOT_READY;
        return false;
    }
    /* A bounded read first distinguishes an unavailable backend from an empty
     * journal. Old application bytes and interrupted banks are simply invalid. */
    uint32_t probe;
    if (!io.read(io.context, ALPHA_EEPROM_FLASH_START, &probe, sizeof probe) ||
        !io.read(io.context, ALPHA_EEPROM_FLASH_END - sizeof probe, &probe, sizeof probe)) {
        j->error = ALPHA_EEPROM_ERROR_READ;
        return false;
    }
    uint32_t ga = 0, gb = 0;
    bool a = valid_bank(j, 0, true, &ga);
    bool b = valid_bank(j, 1, true, &gb);
    /* Unsigned half-range comparison handles generation wrap without an
     * implementation-defined conversion to signed integers. */
    if (a && b) j->active_bank = ((gb - ga) != 0 && (gb - ga) < 0x80000000u) ? 1 : 0;
    else if (a) j->active_bank = 0;
    else if (b) j->active_bank = 1;
    if (j->active_bank >= 0) {
        j->generation = j->active_bank ? gb : ga;
        if (!io.read(io.context, bank_address((unsigned)j->active_bank) + ALPHA_EEPROM_HEADER_SIZE, j->bytes, sizeof j->bytes)) {
            j->error = ALPHA_EEPROM_ERROR_READ;
            return false;
        }
    }
    j->ready = true;
    return true;
}

static bool fits(size_t offset, size_t length) {
    return offset <= ALPHA_EEPROM_SIZE && length <= ALPHA_EEPROM_SIZE - offset;
}

bool alpha_eeprom_journal_read(const alpha_eeprom_journal_t *j, size_t offset, void *data, size_t length) {
    if (!fits(offset, length)) return false;
    if (length) memcpy(data, j->bytes + offset, length);
    return true;
}

bool alpha_eeprom_journal_write(alpha_eeprom_journal_t *j, size_t offset, const void *data, size_t length) {
    if (!fits(offset, length)) {
        j->error = ALPHA_EEPROM_ERROR_BOUNDS;
        return false;
    }
    /* Keep a RAM view if the flash backend is unavailable, but never report it
     * as durable: READY is clear, ERROR remains set, and flush returns false. */
    if (length && memcmp(j->bytes + offset, data, length) != 0) {
        memcpy(j->bytes + offset, data, length);
        j->dirty = true;
    }
    return true;
}

void alpha_eeprom_journal_clear(alpha_eeprom_journal_t *j) {
    /* QMK's EEPROM driver erase convention is zero, not erased NOR (0xFF). */
    for (unsigned i = 0; i < ALPHA_EEPROM_SIZE; i++) {
        if (j->bytes[i]) j->dirty = true;
        j->bytes[i] = 0;
    }
}

static bool fail(alpha_eeprom_journal_t *j, uint8_t error) {
    j->error = error;
    j->ready = false; /* no automatic retry loop after a hardware fault */
    return false;
}

bool alpha_eeprom_journal_flush(alpha_eeprom_journal_t *j) {
    if (!j->ready) return false;
    if (!j->dirty) return true;
    const unsigned target = j->active_bank == 0 ? 1u : 0u;
    const uint32_t base = bank_address(target);
    const uint32_t generation = j->generation + 1u;
    uint8_t header[ALPHA_EEPROM_HEADER_SIZE];
    memset(header, 0xFF, sizeof header);
    store32(header, JOURNAL_MAGIC);
    store32(header + 4, JOURNAL_SCHEMA);
    store32(header + 8, generation);
    store32(header + 12, ALPHA_EEPROM_SIZE);
    uint32_t crc = crc_update(UINT32_MAX, header, 16);
    crc = ~crc_update(crc, j->bytes, sizeof j->bytes);
    store32(header + 16, crc);
    store32(header + 20, ~crc);
    store32(header + 24, JOURNAL_SALT);
    for (unsigned offset = 0; offset < ALPHA_EEPROM_BANK_SIZE; offset += ALPHA_EEPROM_PAGE_SIZE) {
        if (!j->io.erase_page(j->io.context, base + offset)) return fail(j, ALPHA_EEPROM_ERROR_ERASE);
    }
    for (unsigned offset = 0; offset < ALPHA_EEPROM_HEADER_SIZE - 4; offset += 4) {
        if (!j->io.program_word(j->io.context, base + offset, load32(header + offset))) return fail(j, ALPHA_EEPROM_ERROR_PROGRAM);
    }
    for (unsigned offset = 0; offset < ALPHA_EEPROM_SIZE; offset += 4) {
        const uint32_t word = load32(j->bytes + offset);
        /* Do not program erased words; each other word is programmed once. */
        if (word != UINT32_MAX && !j->io.program_word(j->io.context, base + ALPHA_EEPROM_HEADER_SIZE + offset, word)) return fail(j, ALPHA_EEPROM_ERROR_PROGRAM);
    }
    uint32_t check;
    if (!valid_bank(j, target, false, &check) || check != generation) return fail(j, ALPHA_EEPROM_ERROR_VERIFY);
    if (!j->io.program_word(j->io.context, base + ALPHA_EEPROM_HEADER_SIZE - 4, JOURNAL_COMMIT)) return fail(j, ALPHA_EEPROM_ERROR_PROGRAM);
    if (!valid_bank(j, target, true, &check) || check != generation) return fail(j, ALPHA_EEPROM_ERROR_VERIFY);
    j->generation = generation;
    j->active_bank = (int8_t)target;
    j->dirty = false;
    j->error = ALPHA_EEPROM_ERROR_NONE;
    j->commits++;
    return true;
}
