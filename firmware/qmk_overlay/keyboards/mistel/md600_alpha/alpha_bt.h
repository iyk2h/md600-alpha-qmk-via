#ifndef MD600_ALPHA_BT_H
#define MD600_ALPHA_BT_H

#include "alpha_frame.h"

/* This is a host-side driver for the unchanged stock Nordic bridge.
 * UART: main MCU PB15 TX, PC0 RX; Nordic P0.18 RX, P0.20 TX.
 * Nominal 500000 baud, 8 data bits, no parity, 1 stop bit, no flow control.
 * Hardware operation, power control, and sleep/wake still need bench testing. */
#define ALPHA_BT_UART_BAUD 500000u
#define ALPHA_BT_QUEUE_CAPACITY 64u
#define ALPHA_BT_KEY_CAPACITY 19u
#define ALPHA_BT_EVENT_BATCH_MAX 30u

typedef enum {
    ALPHA_BT_OK = 0,
    ALPHA_BT_QUEUE_FULL,
    ALPHA_BT_UNSUPPORTED,
    ALPHA_BT_BAD_ARGUMENT
} alpha_bt_result_t;

typedef struct {
    uint16_t value;
    uint8_t kind; /* internal: 0 = input event, 1 = bridge command */
} alpha_bt_item_t;

typedef struct {
    alpha_frame_parser_t rx;
    alpha_bt_item_t queue[ALPHA_BT_QUEUE_CAPACITY];
    uint8_t head;
    uint8_t count;
    uint8_t keys[ALPHA_BT_KEY_CAPACITY];
    uint8_t modifiers;
    uint16_t consumer_code;
    uint16_t system_code;
    uint8_t sequence;
    uint8_t pending[ALPHA_FRAME_PAYLOAD_MAX];
    uint8_t pending_size;
    uint8_t pending_items;
    bool pending_sent;
    bool initialized;
    bool status_valid;
    bool echo_status;
    uint8_t bridge_state[6];
    uint8_t acknowledged_sequence;
    uint8_t reported_battery;
    uint8_t battery;
    bool battery_valid;
    uint8_t leds;
    uint32_t retry_ms;
    uint32_t sent_ms;
    uint32_t last_status_ms;
    uint32_t idle_limit_raw;
    uint32_t idle_remaining_raw;
    uint32_t retransmissions;
} alpha_bt_t;

extern const uint8_t alpha_bt_stock_config[32];

/* Initializes the queue and prepares the stock 7C31/sequence-1 handshake,
 * followed by reliable 7C40 resume of the bridge's currently selected slot.
 * retry_ms is an integration policy, not a recovered stock timer unit.
 * Passing zero selects 100 ms. Does not pair or erase any bond. */
void alpha_bt_init(alpha_bt_t *bt, uint32_t retry_ms);

/* Feed UART bytes in the foreground. No UART I/O occurs in this module. */
void alpha_bt_rx_byte(alpha_bt_t *bt, uint8_t byte, uint32_t now_ms);
/* Returns one complete frame, or zero. Transmit all returned bytes in order.
 * Poll regularly. Failed writes recover at the retry deadline; status echo
 * requests are repeated by the stock bridge if not received. */
size_t alpha_bt_next_frame(alpha_bt_t *bt, uint32_t now_ms,
                           uint8_t frame[ALPHA_FRAME_MAX]);

/* Standard USB HID keyboard usages, without the report ID/reserved byte.
 * Deduplicates keys and atomically queues all report changes, including
 * modifiers. On an error, both the queue and previous report are unchanged.
 * This bridge provides 19 array keys + 8 modifiers, not QMK bitfield NKRO. */
alpha_bt_result_t alpha_bt_submit_keyboard(alpha_bt_t *bt, uint8_t modifiers,
                                          const uint8_t *keys, size_t count);
alpha_bt_result_t alpha_bt_submit_consumer(alpha_bt_t *bt, uint16_t usage);
alpha_bt_result_t alpha_bt_submit_system(alpha_bt_t *bt, uint16_t usage);
alpha_bt_result_t alpha_bt_release_all(alpha_bt_t *bt);
/* Control requests release cached input first, preserve event ordering, and
 * clear the report cache so the caller can submit the current report again. */
alpha_bt_result_t alpha_bt_select_slot(alpha_bt_t *bt, uint8_t slot);
alpha_bt_result_t alpha_bt_reconnect(alpha_bt_t *bt);
/* Resume a stopped bridge before queued input, without replacing its bond.
 * Advertise/pair/connected states already run and do not need this request. */
void alpha_bt_wake_on_input(alpha_bt_t *bt);
/* Explicit pairing replaces the selected slot's bond. Never called by init. */
alpha_bt_result_t alpha_bt_pair_current_slot(alpha_bt_t *bt);
alpha_bt_result_t alpha_bt_disconnect(alpha_bt_t *bt);
void alpha_bt_set_battery(alpha_bt_t *bt, uint8_t percent);
bool alpha_bt_connected(const alpha_bt_t *bt);
uint8_t alpha_bt_keyboard_leds(const alpha_bt_t *bt);

#endif
