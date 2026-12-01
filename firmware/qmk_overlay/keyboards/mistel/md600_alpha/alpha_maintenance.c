/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quantum.h"
#include "raw_hid.h"
#include "alpha_maintenance.h"
#ifdef ALPHA_BUILD_LEFT
#include "alpha_eeprom.h"
#include "alpha_battery.h"
#include "alpha_idle.h"
#endif
#include <string.h>

#define MAINT_PREFIX 0xFE
#define MAINT_VERSION 1
#define MAINT_REBOOT_KEY 0xB00710ADu

static bool reboot_pending;
static uint32_t reboot_requested_at;
static uint8_t last_error;

static uint32_t read32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
        ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void write32(uint8_t *p, uint32_t value) {
    for (uint8_t i = 0; i < 4; ++i) p[i] = (uint8_t)(value >> (8u * i));
}

bool alpha_maintenance_receive(uint8_t *data, uint8_t length) {
    if (length != 32 || data[0] != MAINT_PREFIX) return false;
    const uint8_t command = data[1];
    const uint32_t argument = read32(data + 4);
    const uint8_t requested = data[8];
    data[3] = 0;
    memset(data + 4, 0, 28);
    switch (command) {
        case 1: /* INFO */
            memcpy(data + 4, "ALPH", 4);
            data[8] = MAINT_VERSION;
#ifdef ALPHA_BUILD_LEFT
            data[9] = 0;
            write32(data + 12, 0x04045200);
            write32(data + 20, 0xDC00);
            write32(data + 28, 0x151104D9);
#else
            data[9] = 1;
            write32(data + 12, 0x04046080);
            write32(data + 20, 0x10000);
            write32(data + 28, 0x151204D9);
#endif
            data[10] = 32;
            data[11] = 0x1F; /* version/app/bootinfo/status/reboot */
            write32(data + 16, 0x3200);
            write32(data + 24, 0x00020000); /* software package generation */
            break;
        case 2: /* VERSION_READ: argument is offset in 0x3000 page */
            if (!requested || requested > 28 || argument > 512u - requested) {
                data[3] = 1;
            } else memcpy(data + 4, (const void *)(uintptr_t)(0x3000u + argument), requested);
            break;
        case 3: /* APP_READ: bounded absolute flash read; includes owned journal */
            if (!requested || requested > 28 || argument < 0x3200u || argument > 0x10000u - requested) {
                data[3] = 1;
            } else memcpy(data + 4, (const void *)(uintptr_t)argument, requested);
            break;
        case 4: /* REBOOT: no flash erase/write capability in this protocol */
            if (argument != MAINT_REBOOT_KEY) data[3] = 3;
            else if (reboot_pending) data[3] = 4;
            else {
                clear_keyboard();
                reboot_pending = true;
                reboot_requested_at = timer_read32();
            }
            break;
        case 5: /* BOOT_INFO_READ: only the public 52-byte IAP information block */
            if (!requested || requested > 28 || argument > 52u - requested) {
                data[3] = 1;
            } else memcpy(data + 4, (const void *)(uintptr_t)(0x400u + argument), requested);
            break;
        case 6: /* STATUS: stored settings diagnostics; no writes */
#ifdef ALPHA_BUILD_LEFT
            data[4] = alpha_eeprom_get_status();
            data[5] = alpha_eeprom_get_error();
            write32(data + 8, 0xDC00);
            write32(data + 12, 0xF000);
            write32(data + 16, alpha_eeprom_get_commits());
            {
                uint8_t percent = 0;
                data[20] = alpha_battery_percent(&percent);
                data[21] = percent;
                data[22] = alpha_idle_active();
                data[23] = 1; /* diagnostic layout version */
                write32(data + 24, alpha_battery_raw());
                write32(data + 28, alpha_battery_errors());
            }
#endif
            data[6] = reboot_pending;
            data[7] = last_error;
            break;
        default:
            data[3] = 2;
            break;
    }
    raw_hid_send(data, length);
    return true;
}

#ifdef VIA_ENABLE
/* This QMK revision uses via_command_kb, not raw_hid_receive_kb. */
bool via_command_kb(uint8_t *data, uint8_t length) {
    return alpha_maintenance_receive(data, length);
}
#else
void raw_hid_receive(uint8_t *data, uint8_t length) {
    (void)alpha_maintenance_receive(data, length);
}
#endif

void alpha_maintenance_task(void) {
    if (!reboot_pending || timer_elapsed32(reboot_requested_at) < 100) return;
#ifdef ALPHA_BUILD_LEFT
    if (!alpha_eeprom_flush()) {
        last_error = 5;
        reboot_pending = false;
        return;
    }
#endif
    reboot_pending = false;
    bootloader_jump();
}
