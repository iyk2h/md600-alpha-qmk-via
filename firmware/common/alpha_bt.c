#include "alpha_bt.h"

#include <string.h>

const uint8_t alpha_bt_stock_config[32] = {
    0x00, 0x00, 0x10, 0x00, 0xb8, 0x0b, 0x28, 0x00,
    0x50, 0x46, 0xa0, 0x00, 0x7f, 0xff, 0xff, 0xff,
    'M', 'I', 'S', 'T', 'E', 'L', 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00
};

static const uint16_t consumer_usages[] = {
    0x0183, 0x018a, 0x0192, 0x0194, 0x00cd, 0x00b7, 0x00b6,
    0x00b5, 0x00e2, 0x00ea, 0x00e9, 0x0221, 0x0223, 0x0224,
    0x0225, 0x0226, 0x0227, 0x022a, 0x01ca,
    0x006f, 0x0070, 0x0072, 0x0075, 0x029f, 0x02a2
};

static uint32_t get32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void put16(uint8_t *p, uint16_t value) {
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
}

static bool contains(const uint8_t *keys, size_t count, uint8_t key) {
    for (size_t i = 0; i < count; ++i) {
        if (keys[i] == key) {
            return true;
        }
    }
    return false;
}

static void enqueue(alpha_bt_t *bt, uint8_t kind, uint16_t value) {
    uint8_t tail = (uint8_t)((bt->head + bt->count) % ALPHA_BT_QUEUE_CAPACITY);
    bt->queue[tail].kind = kind;
    bt->queue[tail].value = value;
    ++bt->count;
}

void alpha_bt_init(alpha_bt_t *bt, uint32_t retry_ms) {
    memset(bt, 0, sizeof(*bt));
    bt->retry_ms = retry_ms ? retry_ms : 100u;
    bt->sequence = 1;
    bt->pending[0] = 0x7c;
    bt->pending[1] = 0x31;
    bt->pending[2] = 1;
    memcpy(bt->pending + 4, alpha_bt_stock_config, sizeof(alpha_bt_stock_config));
    bt->pending_size = 36;
}

static void receive_status(alpha_bt_t *bt, const uint8_t *body, uint8_t length,
                           uint32_t now_ms) {
    if (length < 14 || body[0] != 0x7c || body[1] != 0x34) {
        return;
    }
    bt->status_valid = true;
    bt->last_status_ms = now_ms;
    bt->acknowledged_sequence = body[2];
    bt->reported_battery = body[4];
    bt->leds = body[5];
    memcpy(bt->bridge_state, body + 8, sizeof(bt->bridge_state));
    if (length >= 24) {
        bt->idle_limit_raw = get32(body + 16);
        bt->idle_remaining_raw = get32(body + 20);
    }
    /* A matching 7C34 status echo is intentionally NOT acknowledged by the
     * bridge. It is sent outside the reliable command queue. */
    bt->echo_status = true;
    if (!bt->pending_sent || bt->pending_size == 0 ||
        body[2] != bt->pending[2]) {
        return;
    }
    // Transport receipt while offline is not proof that the host got a key.
    if (bt->pending[1] == 0x35 && bt->bridge_state[0] != 4) return;
    const bool configuration_ack = bt->pending[1] == 0x31;
    const bool resume_ack = bt->pending[1] == 0x40 && bt->pending_items == 0;
    bt->head = (uint8_t)((bt->head + bt->pending_items) % ALPHA_BT_QUEUE_CAPACITY);
    bt->count = (uint8_t)(bt->count - bt->pending_items);
    bt->pending_items = 0;
    bt->pending_size = 0;
    bt->pending_sent = false;
    if (configuration_ack) {
        /* 7C31 stops the active radio mode. The stock main controller sends
         * 7C40 to resume the selected bond (L 0x60F0, BT 0x20244). Put this
         * reliable command ahead of any input already waiting in the ring. */
        memset(bt->pending, 0, sizeof(bt->pending));
        bt->pending[0] = 0x7c;
        bt->pending[1] = 0x40;
        bt->pending[2] = ++bt->sequence;
        bt->pending_size = 4;
    } else if (resume_ack) {
        bt->initialized = true;
    }
}

void alpha_bt_rx_byte(alpha_bt_t *bt, uint8_t byte, uint32_t now_ms) {
    uint8_t body[ALPHA_FRAME_PAYLOAD_MAX];
    uint8_t length;
    if (alpha_frame_feed(&bt->rx, byte, body, &length)) {
        receive_status(bt, body, length, now_ms);
    }
}

static void prepare_next(alpha_bt_t *bt) {
    if (bt->count == 0 || !bt->initialized) {
        return;
    }
    memset(bt->pending, 0, sizeof(bt->pending));
    bt->pending[0] = 0x7c;
    bt->pending[2] = ++bt->sequence;
    if (bt->queue[bt->head].kind == 1) {
        bt->pending[1] = (uint8_t)bt->queue[bt->head].value;
        bt->pending_items = 1;
        bt->pending_size = 4;
        return;
    }
    bt->pending[1] = 0x35;
    uint8_t count = 0;
    while (count < bt->count && count < ALPHA_BT_EVENT_BATCH_MAX) {
        uint8_t index = (uint8_t)((bt->head + count) % ALPHA_BT_QUEUE_CAPACITY);
        if (bt->queue[index].kind != 0) {
            break;
        }
        put16(bt->pending + 4 + 2u * count, bt->queue[index].value);
        ++count;
    }
    bt->pending[3] = count;
    bt->pending_items = count;
    bt->pending_size = (uint8_t)(4u + 2u * count);
}

size_t alpha_bt_next_frame(alpha_bt_t *bt, uint32_t now_ms,
                           uint8_t frame[ALPHA_FRAME_MAX]) {
    if (bt->echo_status && bt->status_valid) {
        uint8_t body[14] = {0x7c, 0x34};
        body[2] = bt->acknowledged_sequence;
        body[4] = bt->battery_valid ? bt->battery : bt->reported_battery;
        body[5] = bt->leds;
        memcpy(body + 8, bt->bridge_state, sizeof(bt->bridge_state));
        bt->echo_status = false;
        return alpha_frame_encode(body, sizeof(body), frame);
    }
    // A newer status may reveal sleep after the triggering key arrived.
    // Retry wake from queued input so a second physical press is unnecessary.
    if (bt->count && bt->queue[bt->head].kind == 0) alpha_bt_wake_on_input(bt);
    if (bt->pending_size == 0) {
        prepare_next(bt);
    }
    // Preserve first wake/tap edges until the radio reports an actual link.
    if (bt->pending_size && bt->pending[1] == 0x35 && !alpha_bt_connected(bt)) {
        return 0;
    }
    if (bt->pending_size == 0 ||
        (bt->pending_sent && (uint32_t)(now_ms - bt->sent_ms) < bt->retry_ms)) {
        return 0;
    }
    if (bt->pending_sent) {
        ++bt->retransmissions;
    }
    bt->pending_sent = true;
    bt->sent_ms = now_ms;
    return alpha_frame_encode(bt->pending, bt->pending_size, frame);
}

alpha_bt_result_t alpha_bt_submit_keyboard(alpha_bt_t *bt, uint8_t modifiers,
                                          const uint8_t *keys, size_t count) {
    if (count > ALPHA_BT_KEY_CAPACITY || (count != 0 && keys == NULL)) {
        return ALPHA_BT_BAD_ARGUMENT;
    }
    uint8_t unique[ALPHA_BT_KEY_CAPACITY] = {0};
    size_t unique_count = 0;
    for (size_t i = 0; i < count; ++i) {
        uint8_t key = keys[i];
        if (key == 0 || contains(unique, unique_count, key)) {
            continue;
        }
        /* In this bridge B0..BF mean mouse buttons, and EC..FE consumer
         * commands. Do not silently misinterpret these as keyboard usages. */
        if (key < 4 || key >= 0xe0 || (key >= 0xb0 && key <= 0xbf)) {
            return ALPHA_BT_UNSUPPORTED;
        }
        unique[unique_count++] = key;
    }
    uint16_t events[2u * ALPHA_BT_KEY_CAPACITY + 8u];
    size_t changes = 0;
    for (size_t i = 0; i < ALPHA_BT_KEY_CAPACITY; ++i) {
        if (bt->keys[i] && !contains(unique, unique_count, bt->keys[i])) {
            events[changes++] = bt->keys[i];
        }
    }
    for (unsigned bit = 0; bit < 8; ++bit) {
        uint8_t mask = (uint8_t)(1u << bit);
        if ((bt->modifiers ^ modifiers) & mask) {
            events[changes++] = (uint16_t)((0xe0u + bit) |
                                  ((modifiers & mask) ? 0x8000u : 0));
        }
    }
    for (size_t i = 0; i < unique_count; ++i) {
        if (!contains(bt->keys, ALPHA_BT_KEY_CAPACITY, unique[i])) {
            events[changes++] = (uint16_t)(0x8000u | unique[i]);
        }
    }
    if (changes > ALPHA_BT_QUEUE_CAPACITY - bt->count) {
        return ALPHA_BT_QUEUE_FULL;
    }
    for (size_t i = 0; i < changes; ++i) {
        enqueue(bt, 0, events[i]);
    }
    memcpy(bt->keys, unique, sizeof(bt->keys));
    bt->modifiers = modifiers;
    return ALPHA_BT_OK;
}

static alpha_bt_result_t submit_special(alpha_bt_t *bt, uint16_t code,
                                        uint16_t *previous) {
    if (code == *previous) {
        return ALPHA_BT_OK;
    }
    unsigned required = (*previous != 0) + (code != 0);
    if (required > ALPHA_BT_QUEUE_CAPACITY - bt->count) {
        return ALPHA_BT_QUEUE_FULL;
    }
    if (*previous) {
        enqueue(bt, 0, *previous);
    }
    if (code) {
        enqueue(bt, 0, (uint16_t)(0x8000u | code));
    }
    *previous = code;
    return ALPHA_BT_OK;
}

alpha_bt_result_t alpha_bt_submit_consumer(alpha_bt_t *bt, uint16_t usage) {
    if (usage == 0) {
        return submit_special(bt, 0, &bt->consumer_code);
    }
    for (size_t i = 0; i < sizeof(consumer_usages) / sizeof(consumer_usages[0]); ++i) {
        if (consumer_usages[i] == usage) {
            uint16_t code = (uint16_t)(i < 19 ? 0xecu + i : 0x1b0u + i - 19u);
            return submit_special(bt, code, &bt->consumer_code);
        }
    }
    return ALPHA_BT_UNSUPPORTED;
}

alpha_bt_result_t alpha_bt_submit_system(alpha_bt_t *bt, uint16_t usage) {
    if (usage != 0 && (usage < 0x81 || usage > 0x83)) {
        return ALPHA_BT_UNSUPPORTED;
    }
    return submit_special(bt, usage ? (uint16_t)(usage + 0x68u) : 0,
                          &bt->system_code);
}

static unsigned release_count(const alpha_bt_t *bt) {
    unsigned count = (bt->consumer_code != 0) + (bt->system_code != 0);
    for (unsigned bit = 0; bit < 8; ++bit) {
        count += !!(bt->modifiers & (1u << bit));
    }
    for (size_t i = 0; i < ALPHA_BT_KEY_CAPACITY; ++i) {
        count += bt->keys[i] != 0;
    }
    return count;
}

alpha_bt_result_t alpha_bt_release_all(alpha_bt_t *bt) {
    if (release_count(bt) > ALPHA_BT_QUEUE_CAPACITY - bt->count) {
        return ALPHA_BT_QUEUE_FULL;
    }
    (void)alpha_bt_submit_keyboard(bt, 0, NULL, 0);
    (void)alpha_bt_submit_consumer(bt, 0);
    (void)alpha_bt_submit_system(bt, 0);
    return ALPHA_BT_OK;
}

static alpha_bt_result_t control(alpha_bt_t *bt, uint8_t command) {
    if (bt->initialized && !alpha_bt_connected(bt)) {
        if (bt->pending_size && bt->pending[1] != 0x35) return ALPHA_BT_QUEUE_FULL;
        // An explicit output/slot/pair request cancels stale offline typing;
        // never replay it to a different host or strand control behind it.
        bt->head = bt->count = bt->pending_items = bt->pending_size = 0;
        bt->pending_sent = false;
        bt->modifiers = 0;
        bt->consumer_code = bt->system_code = 0;
        memset(bt->keys, 0, sizeof(bt->keys));
    }
    if (release_count(bt) + 1u > ALPHA_BT_QUEUE_CAPACITY - bt->count) {
        return ALPHA_BT_QUEUE_FULL;
    }
    (void)alpha_bt_release_all(bt);
    enqueue(bt, 1, command);
    return ALPHA_BT_OK;
}

alpha_bt_result_t alpha_bt_select_slot(alpha_bt_t *bt, uint8_t slot) {
    if (slot > 2) {
        return ALPHA_BT_BAD_ARGUMENT;
    }
    return control(bt, (uint8_t)(0xc0u + slot));
}

alpha_bt_result_t alpha_bt_reconnect(alpha_bt_t *bt) {
    return control(bt, 0x40);
}

void alpha_bt_wake_on_input(alpha_bt_t *bt) {
    if (!bt->initialized || !bt->status_valid ||
        (bt->bridge_state[0] >= 2 && bt->bridge_state[0] <= 4)) return;
    if (bt->pending_size && bt->pending[1] != 0x35) return;
    // Input records remain in the ring until their own ACK. A fresh resume
    // sequence supersedes an offline pending input frame without losing it.
    memset(bt->pending, 0, sizeof(bt->pending));
    bt->pending[0] = 0x7c;
    bt->pending[1] = 0x40;
    bt->pending[2] = ++bt->sequence;
    bt->pending_size = 4;
    bt->pending_items = 0;
    bt->pending_sent = false;
}

alpha_bt_result_t alpha_bt_pair_current_slot(alpha_bt_t *bt) {
    return control(bt, 0x60);
}

alpha_bt_result_t alpha_bt_disconnect(alpha_bt_t *bt) {
    return control(bt, 0x01);
}

void alpha_bt_set_battery(alpha_bt_t *bt, uint8_t percent) {
    bt->battery = percent > 100 ? 100 : percent;
    bt->battery_valid = true;
    if (bt->status_valid) {
        bt->echo_status = true;
    }
}

bool alpha_bt_connected(const alpha_bt_t *bt) {
    return bt->initialized && bt->status_valid && bt->bridge_state[0] == 4;
}

uint8_t alpha_bt_keyboard_leds(const alpha_bt_t *bt) {
    return bt->status_valid ? (uint8_t)(bt->leds & 7u) : 0;
}
