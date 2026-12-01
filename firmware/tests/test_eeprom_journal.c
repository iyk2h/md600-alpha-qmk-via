/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_eeprom_journal.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

enum { FLASH_BYTES = ALPHA_EEPROM_FLASH_END - ALPHA_EEPROM_FLASH_START };
typedef struct {
    uint8_t bytes[FLASH_BYTES];
    uint8_t programmed[FLASH_BYTES / 4];
    unsigned operations;
    unsigned cut;
    unsigned cut_mode; /* 0 before operation, 1 torn operation, 2 after operation */
} simulated_flash_t;

static bool in_bounds(uint32_t address, size_t length) {
    return address >= ALPHA_EEPROM_FLASH_START && address <= ALPHA_EEPROM_FLASH_END &&
           length <= ALPHA_EEPROM_FLASH_END - address;
}

static bool read_flash(void *context, uint32_t address, void *out, size_t length) {
    simulated_flash_t *f = context;
    assert(in_bounds(address, length));
    memcpy(out, f->bytes + address - ALPHA_EEPROM_FLASH_START, length);
    return true;
}

static bool erase_flash(void *context, uint32_t address) {
    simulated_flash_t *f = context;
    assert(in_bounds(address, ALPHA_EEPROM_PAGE_SIZE) && address % ALPHA_EEPROM_PAGE_SIZE == 0);
    const unsigned offset = address - ALPHA_EEPROM_FLASH_START;
    const bool cut = f->operations++ == f->cut;
    if (cut && f->cut_mode == 0) return false;
    const unsigned length = cut && f->cut_mode == 1 ? ALPHA_EEPROM_PAGE_SIZE / 2 : ALPHA_EEPROM_PAGE_SIZE;
    memset(f->bytes + offset, 0xFF, length);
    memset(f->programmed + offset / 4, 0, length / 4);
    return !cut;
}

static bool program_flash(void *context, uint32_t address, uint32_t value) {
    simulated_flash_t *f = context;
    assert(in_bounds(address, 4) && address % 4 == 0);
    const unsigned offset = address - ALPHA_EEPROM_FLASH_START;
    /* Model the actual Holtek restriction: even another 1->0 write to the
     * same word is forbidden until page erase, not merely NOR bit rules. */
    assert(!f->programmed[offset / 4]);
    for (unsigned i = 0; i < 4; i++) assert(f->bytes[offset + i] == 0xFF);
    const bool cut = f->operations++ == f->cut;
    if (cut && f->cut_mode == 0) return false;
    const unsigned length = cut && f->cut_mode == 1 ? 2 : 4;
    for (unsigned i = 0; i < length; i++) f->bytes[offset + i] = (uint8_t)(value >> (i * 8));
    f->programmed[offset / 4] = 1;
    return !cut;
}

static alpha_eeprom_io_t io_for(simulated_flash_t *f) {
    alpha_eeprom_io_t io = {f, read_flash, erase_flash, program_flash};
    return io;
}

static void init_flash(simulated_flash_t *f) {
    memset(f, 0, sizeof *f);
    /* Old stock application instructions can occupy the journal on first
     * boot; they must never be interpreted as a valid EEPROM record. */
    memset(f->bytes, 0xA5, sizeof f->bytes);
    memset(f->programmed, 1, sizeof f->programmed);
    f->cut = UINT32_MAX;
}

static void pattern(uint8_t *bytes, uint8_t seed) {
    for (unsigned i = 0; i < ALPHA_EEPROM_SIZE; i++) bytes[i] = (uint8_t)(seed + i * 37u);
}

int main(void) {
    simulated_flash_t base;
    alpha_eeprom_journal_t j, boot;
    uint8_t first[ALPHA_EEPROM_SIZE], second[ALPHA_EEPROM_SIZE], blank[ALPHA_EEPROM_SIZE];
    pattern(first, 19);
    pattern(second, 137);
    memset(blank, 0xFF, sizeof blank);
    init_flash(&base);
    assert(alpha_eeprom_journal_init(&j, io_for(&base)));
    assert(j.active_bank == -1 && !j.dirty && !memcmp(j.bytes, blank, sizeof blank));
    assert(alpha_eeprom_journal_write(&j, 0, first, sizeof first));
    assert(alpha_eeprom_journal_flush(&j));
    const unsigned commit_operations = base.operations;
    assert(commit_operations == 525); /* 5 erases, 7 header words, 512 data words, commit */
    assert(j.active_bank == 0 && j.generation == 1 && j.commits == 1 && !j.dirty);
    assert(alpha_eeprom_journal_init(&boot, io_for(&base)));
    assert(!memcmp(boot.bytes, first, sizeof first));

    /* No new flash wear for an unchanged write or flush. */
    assert(alpha_eeprom_journal_write(&j, 0, first, sizeof first));
    assert(alpha_eeprom_journal_flush(&j));
    assert(base.operations == commit_operations);
    assert(!alpha_eeprom_journal_write(&j, SIZE_MAX, second, 1));
    assert(!alpha_eeprom_journal_write(&j, ALPHA_EEPROM_SIZE, second, 1));
    assert(!alpha_eeprom_journal_write(&j, ALPHA_EEPROM_SIZE - 1, second, SIZE_MAX));
    assert(alpha_eeprom_journal_write(&j, ALPHA_EEPROM_SIZE, second, 0));
    assert(!alpha_eeprom_journal_read(&j, ALPHA_EEPROM_SIZE, second, 1));
    assert(!memcmp(j.bytes, first, sizeof first));

    unsigned cut_cases = 0;
    for (unsigned initial = 0; initial < 2; initial++) {
        for (unsigned mode = 0; mode < 3; mode++) {
            for (unsigned cut = 0; cut <= commit_operations; cut++) {
                simulated_flash_t f = base;
                if (initial) init_flash(&f);
                f.operations = 0;
                f.cut = cut;
                f.cut_mode = mode;
                assert(alpha_eeprom_journal_init(&j, io_for(&f)));
                assert(alpha_eeprom_journal_write(&j, 0, second, sizeof second));
                const bool saved = alpha_eeprom_journal_flush(&j);
                if (cut < commit_operations) assert(!saved && !j.ready && j.dirty && j.error);
                else assert(saved && !j.dirty);
                f.cut = UINT32_MAX; /* reboot after power returns */
                assert(alpha_eeprom_journal_init(&boot, io_for(&f)));
                const uint8_t *old = initial ? blank : first;
                assert(!memcmp(boot.bytes, old, sizeof first) || !memcmp(boot.bytes, second, sizeof second));
                if (saved || (cut == commit_operations - 1 && mode == 2)) assert(!memcmp(boot.bytes, second, sizeof second));
                else assert(!memcmp(boot.bytes, old, sizeof first));
                cut_cases++;
            }
        }
    }

    /* Torn updates when the inactive bank itself contains an older valid
     * snapshot: erase that bank, but never erase the current active bank. */
    simulated_flash_t both = base;
    assert(alpha_eeprom_journal_init(&j, io_for(&both)));
    assert(alpha_eeprom_journal_write(&j, 0, second, sizeof second));
    assert(alpha_eeprom_journal_flush(&j));
    assert(j.active_bank == 1);
    for (unsigned cut = 0; cut < commit_operations; cut++) {
        simulated_flash_t f = both;
        f.operations = 0; f.cut = cut; f.cut_mode = 1;
        assert(alpha_eeprom_journal_init(&j, io_for(&f)));
        assert(alpha_eeprom_journal_write(&j, 0, first, sizeof first));
        assert(!alpha_eeprom_journal_flush(&j));
        f.cut = UINT32_MAX;
        assert(alpha_eeprom_journal_init(&boot, io_for(&f)));
        assert(!memcmp(boot.bytes, second, sizeof second));
        cut_cases++;
    }

    /* Header, generation, payload and commit corruption must fall back to
     * the preceding complete bank, never accept a mixed configuration. */
    const unsigned corruption_offsets[] = {0, 4, 8, 12, 16, 20, 24, 28, 32, 1001, 2079};
    for (unsigned i = 0; i < sizeof corruption_offsets / sizeof corruption_offsets[0]; i++) {
        simulated_flash_t f = both;
        f.bytes[ALPHA_EEPROM_BANK_SIZE + corruption_offsets[i]] ^= 1;
        assert(alpha_eeprom_journal_init(&boot, io_for(&f)));
        assert(!memcmp(boot.bytes, first, sizeof first));
    }

    /* Monotonic generation selection across UINT32_MAX -> 0. */
    simulated_flash_t wrap;
    init_flash(&wrap);
    assert(alpha_eeprom_journal_init(&j, io_for(&wrap)));
    j.generation = UINT32_MAX - 1;
    assert(alpha_eeprom_journal_write(&j, 0, first, sizeof first));
    assert(alpha_eeprom_journal_flush(&j) && j.generation == UINT32_MAX);
    assert(alpha_eeprom_journal_write(&j, 0, second, sizeof second));
    assert(alpha_eeprom_journal_flush(&j) && j.generation == 0);
    assert(alpha_eeprom_journal_init(&boot, io_for(&wrap)));
    assert(boot.active_bank == 1 && boot.generation == 0 && !memcmp(boot.bytes, second, sizeof second));
    alpha_eeprom_journal_clear(&boot);
    assert(alpha_eeprom_journal_flush(&boot));
    assert(alpha_eeprom_journal_init(&j, io_for(&wrap)));
    for (unsigned i = 0; i < ALPHA_EEPROM_SIZE; i++) assert(j.bytes[i] == 0);

    /* No backend means no persistence success, including an empty flush. */
    alpha_eeprom_io_t missing = {0};
    assert(!alpha_eeprom_journal_init(&j, missing));
    assert(!alpha_eeprom_journal_flush(&j));
    printf("%u power-cut cases; corruption fallback, generation wrap, bounds, no-op wear and zero-reset passed\n", cut_cases);
    return 0;
}
