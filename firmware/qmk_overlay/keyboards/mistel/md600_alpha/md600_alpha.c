/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quantum.h"
#include "hal.h"
#include "usb_device_state.h"
#include "alpha_maintenance.h"
#ifdef ALPHA_BUILD_LEFT
#include "alpha_eeprom.h"
#include "alpha_battery.h"
#endif

// Exact words from the respective official payloads at app offset 0x9F8.
#ifdef ALPHA_BUILD_LEFT
__attribute__((section(".iap_header"), used))
static const uint32_t iap_header[3] = {0x04045200, 0x34000001, 0x00020004};
#else
__attribute__((section(".iap_header"), used))
static const uint32_t iap_header[3] = {0x04046080, 0x34000001, 0x00020004};
#endif

void notify_usb_device_state_change_kb(struct usb_device_state state) {
    if (state.configure_state == USB_DEVICE_STATE_SUSPEND) {
        // Stock USB-off path retains the trim field and selects manual trim.
        CKCU->HSICR = (CKCU->HSICR & ~0xFFu) | 0x11u;
    } else {
        // USB start/resume uses SOF-driven automatic HSI trimming.
        CKCU->HSICR = (CKCU->HSICR & ~0x30u) | 0x23u;
    }
    notify_usb_device_state_change_user(state);
}

void matrix_scan_kb(void) {
    // Stock L/R code reloads this watchdog. Do not presume IAP disabled it.
    *((volatile uint32_t *)0x40068000) = 0x5FA00001;
#ifdef ALPHA_BUILD_LEFT
    alpha_battery_task();
    alpha_eeprom_task();
#endif
    matrix_scan_user();
}

void keyboard_post_init_kb(void) {
#ifdef ALPHA_BUILD_LEFT
    alpha_battery_init();
#endif
    keyboard_post_init_user();
}

void housekeeping_task_kb(void) {
    alpha_maintenance_task();
    housekeeping_task_user();
}

void mcu_reset(void) {
    *((volatile uint32_t *)IAP_MAGIC_LOCATION) = 0x55AAFAF0;
    __disable_irq();
    NVIC_SystemReset();
}

void bootloader_jump(void) {
    // Matches stock Alpha's request word. Recovery has NOT been bench-tested.
    *((volatile uint32_t *)IAP_MAGIC_LOCATION) = IAP_MAGIC_VALUE;
    __disable_irq();
    NVIC_SystemReset();
}
