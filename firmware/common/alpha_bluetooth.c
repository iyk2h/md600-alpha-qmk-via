/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quantum.h"
#include "bluetooth.h"
#include "connection.h"
#include "alpha_bt.h"
#include "alpha_uart.h"
#include "alpha_bluetooth.h"
#include "alpha_battery.h"
#include <string.h>

static alpha_bt_t bridge;
static uint8_t tx[ALPHA_FRAME_MAX];
static size_t tx_size, tx_offset;
static report_keyboard_t desired_keyboard;
static uint16_t desired_consumer, desired_system;
static bool have_keyboard, have_consumer, have_system;
static uint8_t control_command;
static bool was_selected;
static bool was_connected;
static bool reconcile_connection;

void bluetooth_init(void) {
    alpha_uart_bt_init();
    alpha_bt_init(&bridge, 100);
    tx_size = tx_offset = 0;
    memset(&desired_keyboard, 0, sizeof(desired_keyboard));
    desired_consumer = desired_system = 0;
    have_keyboard = have_consumer = have_system = false;
    was_selected = was_connected = reconcile_connection = false;
    control_command = 0;
}

bool bluetooth_is_connected(void) {
    return alpha_bt_connected(&bridge);
}

bool bluetooth_can_send_nkro(void) {
    // This build uses the standard six-key QMK report for both transports.
    return false;
}

uint8_t bluetooth_keyboard_leds(void) {
    return alpha_bt_keyboard_leds(&bridge);
}

bool alpha_bluetooth_request(uint8_t command) {
    if (!((command >= 0xC0 && command <= 0xC2) || command == 0x60 ||
          command == 0x40 || command == 0x01)) {
        return false;
    }
    if (control_command) return false;
    control_command = command;
    return true;
}

void bluetooth_send_keyboard(report_keyboard_t *report) {
    alpha_bt_wake_on_input(&bridge);
    desired_keyboard = *report;
    // Queue each edge immediately: tap macros can press and release a key
    // before the next bluetooth_task() invocation.
    have_keyboard = alpha_bt_submit_keyboard(&bridge, report->mods,
        report->keys, sizeof(report->keys)) == ALPHA_BT_QUEUE_FULL;
}

void bluetooth_send_consumer(uint16_t usage) {
    if (usage) alpha_bt_wake_on_input(&bridge);
    desired_consumer = usage;
    have_consumer = alpha_bt_submit_consumer(&bridge, usage) == ALPHA_BT_QUEUE_FULL;
}

void bluetooth_send_system(uint16_t usage) {
    if (usage) alpha_bt_wake_on_input(&bridge);
    desired_system = usage;
    have_system = alpha_bt_submit_system(&bridge, usage) == ALPHA_BT_QUEUE_FULL;
}

void bluetooth_task(void) {
    const uint32_t now = timer_read32();
    uint8_t battery;
    if (alpha_battery_percent(&battery) && (!bridge.battery_valid || bridge.battery != battery)) {
        alpha_bt_set_battery(&bridge, battery);
    }
    uint8_t byte;
    for (unsigned i = 0; i < 128 && alpha_uart_read(&SD1, &byte); ++i) {
        alpha_bt_rx_byte(&bridge, byte, now);
    }

    // On output changes, release keys on the previous Bluetooth host.
    const bool selected = connection_get_host() == CONNECTION_HOST_BLUETOOTH;
    const bool connected = alpha_bt_connected(&bridge);
    if (connected && !was_connected && selected) {
        reconcile_connection = true;
    }
    if (!connected || !selected) reconcile_connection = false;
    was_connected = connected;
    if (!selected && was_selected) {
        if (alpha_bt_release_all(&bridge) == ALPHA_BT_OK) {
            memset(&desired_keyboard, 0, sizeof(desired_keyboard));
            desired_consumer = desired_system = 0;
            have_keyboard = have_consumer = have_system = false;
            was_selected = false;
        }
    } else if (selected) {
        was_selected = true;
    }

    if (control_command) {
        alpha_bt_result_t result;
        if (control_command >= 0xC0 && control_command <= 0xC2) {
            result = alpha_bt_select_slot(&bridge, control_command - 0xC0);
        } else if (control_command == 0x60) {
            result = alpha_bt_pair_current_slot(&bridge);
        } else if (control_command == 0x40) {
            result = alpha_bt_reconnect(&bridge);
        } else {
            result = alpha_bt_disconnect(&bridge);
        }
        if (result == ALPHA_BT_OK) {
            control_command = 0;
            have_keyboard = have_consumer = have_system = true;
        }
    }

    /* A radio reconnect can reset the bridge's HID state without changing
     * QMK's explicitly selected output. Retain the desired report and resend
     * it after releases. Retry this step if the event ring is still full. */
    if (reconcile_connection && !control_command) {
        if (alpha_bt_release_all(&bridge) == ALPHA_BT_OK) {
            have_keyboard = have_consumer = have_system = true;
            reconcile_connection = false;
        }
    }

    // Report submissions are atomic. Retry when the queue is full so a key
    // release is not lost merely because the UART/bridge is busy.
    if (!control_command && !reconcile_connection && selected) {
        if (have_keyboard) {
            have_keyboard = alpha_bt_submit_keyboard(&bridge, desired_keyboard.mods,
                desired_keyboard.keys, sizeof(desired_keyboard.keys)) == ALPHA_BT_QUEUE_FULL;
        }
        if (have_consumer) have_consumer = alpha_bt_submit_consumer(&bridge, desired_consumer) == ALPHA_BT_QUEUE_FULL;
        if (have_system) have_system = alpha_bt_submit_system(&bridge, desired_system) == ALPHA_BT_QUEUE_FULL;
    }

    // Queue complete frames without blocking the keyboard scan. Preserve a
    // partial UART write; never interleave frames when the FIFO fills.
    if (tx_offset == tx_size) {
        tx_size = alpha_bt_next_frame(&bridge, now, tx);
        tx_offset = 0;
    }
    if (tx_offset < tx_size) {
        tx_offset += alpha_uart_write(&SD1, tx + tx_offset, tx_size - tx_offset);
    }
}
