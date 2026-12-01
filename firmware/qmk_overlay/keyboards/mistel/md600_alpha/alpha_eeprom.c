/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_eeprom.h"
#include "eeprom_driver.h"
#include "hal.h"
#include "timer.h"
#include <string.h>

#ifndef ALPHA_BUILD_LEFT
#    error "The persistent journal belongs to the left master only"
#endif
#if EEPROM_SIZE != ALPHA_EEPROM_SIZE
#    error "QMK EEPROM_SIZE must match the journal's logical size"
#endif

/* HT32F52342/52 User Manual v1.40, FMC register tables, pp52-66. OPM is a
 * four-bit field at bits[4:1]; the procedural field value 0xA means OPCR=0x14.
 * Explicit constants make that distinction visible during source review. */
#define FMC_OPM_MASK     0x1Eu
#define FMC_OPM_IDLE     0x0Cu
#define FMC_OPM_COMMIT   0x14u
#define FMC_OPM_FINISHED 0x1Cu
#define FMC_WORD_PROGRAM 0x04u
#define FMC_PAGE_ERASE   0x08u
#define FMC_PPEF         (1u << 17)
#define FMC_PREFETCH     (1u << 4)
#define FMC_BRANCH_CACHE (1u << 12)
#define SAVE_QUIET_MS    1000u
#define FMC_WAIT_LIMIT   2000000u

static alpha_eeprom_journal_t journal;
static uint32_t last_change;
static uint8_t hardware_error;

static bool address_fits(uint32_t address, size_t length) {
    return address >= ALPHA_EEPROM_FLASH_START && address <= ALPHA_EEPROM_FLASH_END &&
           length <= ALPHA_EEPROM_FLASH_END - address;
}

static bool hardware_fail(uint8_t error) {
    if (!hardware_error) hardware_error = error;
    return false;
}

static bool geometry_ready(void) {
    /* The actual board's chip marking has not been inspected. Refuse writes
     * unless its runtime geometry matches the documented 52352 flash layout. */
    if (FMC->PSSR != ALPHA_EEPROM_PAGE_SIZE || FMC->PNSR != 255u ||
        (FMC->MDID >> 16) != 0x0376u) return hardware_fail(ALPHA_EEPROM_ERROR_GEOMETRY);
    for (unsigned page = ALPHA_EEPROM_FLASH_START / ALPHA_EEPROM_PAGE_SIZE;
         page < ALPHA_EEPROM_FLASH_END / ALPHA_EEPROM_PAGE_SIZE; page++) {
        const unsigned protection_bit = page / 2u;
        if (!(FMC->PPSR[protection_bit / 32u] & (1u << (protection_bit % 32u))))
            return hardware_fail(ALPHA_EEPROM_ERROR_PROTECTED);
    }
    if (!(CKCU->GCCR & CKCU_GCCR_HSIEN) || !(CKCU->GCSR & CKCU_GCSR_HSIRDY))
        return hardware_fail(ALPHA_EEPROM_ERROR_CLOCK);
    return true;
}

/* .ramtext is copied with .data by ChibiOS startup. No external function call
 * or Flash literal is permitted inside this routine; verify this in the ELF.
 * IRQs are masked only for one FMC operation, never the complete snapshot. */
__attribute__((section(".ramtext"), noinline))
static uint8_t flash_operation(uint32_t address, uint32_t value, uint32_t command) {
    const uint32_t irq_state = __get_PRIMASK();
    __disable_irq();
    uint32_t budget = FMC_WAIT_LIMIT;
    uint32_t mode;
    do {
        mode = FMC->OPCR & FMC_OPM_MASK;
    } while (mode != FMC_OPM_IDLE && mode != FMC_OPM_FINISHED && --budget);
    if (!budget) {
        __set_PRIMASK(irq_state);
        return ALPHA_EEPROM_ERROR_BUSY;
    }
    const uint32_t old_cfcr = FMC->CFCR;
    const uint32_t old_oier = FMC->OIER;
    FMC->CFCR = old_cfcr & ~(FMC_PREFETCH | FMC_BRANCH_CACHE);
    FMC->OIER = 0;
    FMC->OISR = 0x1Bu; /* clear finished/error flags; leave option-byte status */
    *((volatile uint32_t *)0x40068000u) = 0x5FA00001u; /* stock watchdog reload */
    FMC->TADR = address;
    FMC->WRDR = value;
    FMC->OCMR = command;
    __DSB();
    FMC->OPCR = FMC_OPM_COMMIT;
    budget = FMC_WAIT_LIMIT;
    while ((FMC->OPCR & FMC_OPM_MASK) != FMC_OPM_FINISHED && --budget) {}
    __DSB();
    uint8_t error = ALPHA_EEPROM_ERROR_NONE;
    if (!budget) error = ALPHA_EEPROM_ERROR_BUSY;
    else if (FMC->OISR & FMC_PPEF) error = ALPHA_EEPROM_ERROR_PROTECTED;
    else {
        const volatile uint32_t *p = (const volatile uint32_t *)(uintptr_t)address;
        const unsigned words = command == FMC_PAGE_ERASE ? ALPHA_EEPROM_PAGE_SIZE / 4u : 1u;
        const uint32_t expected = command == FMC_PAGE_ERASE ? UINT32_MAX : value;
        for (unsigned i = 0; i < words; i++) {
            if (p[i] != expected) { error = ALPHA_EEPROM_ERROR_VERIFY; break; }
        }
    }
    if (budget) FMC->OPCR = FMC_OPM_IDLE;
    FMC->OISR = 0x1Bu;
    FMC->OIER = old_oier;
    FMC->CFCR = old_cfcr;
    __DSB();
    __ISB();
    __set_PRIMASK(irq_state);
    return error;
}

/* Disable prefetch during data reads so verification observes the array. */
static bool flash_read(void *context, uint32_t address, void *destination, size_t length) {
    (void)context;
    if (!address_fits(address, length)) return hardware_fail(ALPHA_EEPROM_ERROR_BOUNDS);
    const uint32_t old_cfcr = FMC->CFCR;
    FMC->CFCR = old_cfcr & ~FMC_PREFETCH;
    __DSB();
    uint8_t *out = destination;
    const volatile uint8_t *in = (const volatile uint8_t *)(uintptr_t)address;
    for (size_t i = 0; i < length; i++) out[i] = in[i];
    FMC->CFCR = old_cfcr;
    return true;
}

static bool flash_erase(void *context, uint32_t address) {
    (void)context;
    if (!address_fits(address, ALPHA_EEPROM_PAGE_SIZE) || address % ALPHA_EEPROM_PAGE_SIZE)
        return hardware_fail(ALPHA_EEPROM_ERROR_BOUNDS);
    if (!geometry_ready()) return false;
    const uint8_t error = flash_operation(address, 0, FMC_PAGE_ERASE);
    return error ? hardware_fail(error) : true;
}

static bool flash_program(void *context, uint32_t address, uint32_t value) {
    (void)context;
    if (!address_fits(address, 4) || address % 4) return hardware_fail(ALPHA_EEPROM_ERROR_BOUNDS);
    if (!geometry_ready()) return false;
    uint32_t previous;
    if (!flash_read(NULL, address, &previous, sizeof previous) || previous != UINT32_MAX)
        return hardware_fail(ALPHA_EEPROM_ERROR_PROGRAM);
    const uint8_t error = flash_operation(address, value, FMC_WORD_PROGRAM);
    return error ? hardware_fail(error) : true;
}

void eeprom_driver_init(void) {
    hardware_error = 0;
    alpha_eeprom_io_t io = {NULL, flash_read, flash_erase, flash_program};
    alpha_eeprom_journal_init(&journal, io);
    if (!geometry_ready()) journal.ready = false;
    last_change = timer_read32();
}

void eeprom_driver_format(bool erase) {
    if (erase) eeprom_driver_erase();
}

void eeprom_driver_erase(void) {
    alpha_eeprom_journal_clear(&journal);
    last_change = timer_read32();
}

void eeprom_read_block(void *buffer, const void *address, size_t length) {
    if (!alpha_eeprom_journal_read(&journal, (uintptr_t)address, buffer, length))
        memset(buffer, 0xFF, length);
}

void eeprom_write_block(const void *buffer, void *address, size_t length) {
    const size_t offset = (uintptr_t)address;
    if (offset > ALPHA_EEPROM_SIZE || length > ALPHA_EEPROM_SIZE - offset) {
        journal.error = ALPHA_EEPROM_ERROR_BOUNDS;
        return;
    }
    if (length && memcmp(journal.bytes + offset, buffer, length) != 0) {
        alpha_eeprom_journal_write(&journal, offset, buffer, length);
        last_change = timer_read32();
    }
}

bool alpha_eeprom_flush(void) {
    if (hardware_error) return false;
    return alpha_eeprom_journal_flush(&journal);
}

void alpha_eeprom_task(void) {
    if (journal.ready && journal.dirty && !hardware_error && timer_elapsed32(last_change) >= SAVE_QUIET_MS)
        (void)alpha_eeprom_flush();
}

uint8_t alpha_eeprom_get_error(void) {
    return hardware_error ? hardware_error : journal.error;
}

uint8_t alpha_eeprom_get_status(void) {
    return (journal.ready && !hardware_error ? ALPHA_EEPROM_STATUS_READY : 0u) |
           (journal.dirty ? ALPHA_EEPROM_STATUS_DIRTY : 0u) |
           (journal.active_bank >= 0 ? ALPHA_EEPROM_STATUS_VALID : 0u) |
           (alpha_eeprom_get_error() ? ALPHA_EEPROM_STATUS_ERROR : 0u);
}

uint32_t alpha_eeprom_get_commits(void) {
    return journal.commits;
}
