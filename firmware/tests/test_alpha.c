/* Native protocol tests. This file never opens a serial port or USB device.
 * Golden CRCs were computed with Python's independent binascii.crc_hqx. */
#include "alpha_bt.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static uint8_t decode(const uint8_t *frame, size_t length, uint8_t *body) {
    alpha_frame_parser_t parser;
    alpha_frame_parser_init(&parser);
    uint8_t size = 0;
    unsigned frames = 0;
    for (size_t i = 0; i < length; ++i) {
        frames += alpha_frame_feed(&parser, frame[i], body, &size);
    }
    assert(frames == 1);
    return size;
}

static void status(alpha_bt_t *bt, uint8_t sequence, uint8_t state,
                   uint8_t leds, uint32_t now_ms) {
    uint8_t body[24] = {0x7c, 0x34};
    uint8_t frame[ALPHA_FRAME_MAX];
    body[2] = sequence;
    body[4] = 100;
    body[5] = leds;
    body[8] = state;
    body[9] = 1;
    body[10] = 2;
    size_t size = alpha_frame_encode(body, sizeof(body), frame);
    for (size_t i = 0; i < size; ++i) {
        alpha_bt_rx_byte(bt, frame[i], now_ms);
    }
}

static void ready(alpha_bt_t *bt) {
    uint8_t frame[ALPHA_FRAME_MAX], body[ALPHA_FRAME_PAYLOAD_MAX];
    alpha_bt_init(bt, 100);
    assert(alpha_bt_next_frame(bt, 0, frame) == 42);
    status(bt, 1, 4, 0, 1);
    assert(!alpha_bt_connected(bt));
    assert(decode(frame, 42, body) == 36);
    assert(body[0] == 0x7c && body[1] == 0x31 && body[2] == 1);
    assert(alpha_bt_next_frame(bt, 1, frame) == 20); /* unacknowledged echo */
    assert(alpha_bt_next_frame(bt, 2, frame) == 10); /* reconnect current slot */
    assert(decode(frame, 10, body) == 4 && body[1] == 0x40 && body[2] == 2);
    status(bt, 2, 4, 0, 3);
    assert(alpha_bt_connected(bt));
    assert(alpha_bt_next_frame(bt, 3, frame) == 20);
    assert(alpha_bt_next_frame(bt, 4, frame) == 0);
}

static void test_crc_and_framing(void) {
    static const uint8_t payload[] = {0x7c, 0x35, 2, 2, 4, 0x80, 0xe1, 0x80};
    static const uint8_t golden[] = {
        0x08, 0x76, 0xf7, 0x89, 0x08, 0xa8,
        0x7c, 0x35, 0x02, 0x02, 0x04, 0x80, 0xe1, 0x80
    };
    uint8_t frame[ALPHA_FRAME_MAX], out[ALPHA_FRAME_PAYLOAD_MAX];
    assert(alpha_crc16((const uint8_t *)"123456789", 9) == 0x31c3);
    assert(alpha_frame_encode(payload, sizeof(payload), frame) == sizeof(golden));
    assert(memcmp(frame, golden, sizeof(golden)) == 0);
    assert(decode(frame, sizeof(golden), out) == sizeof(payload));
    assert(memcmp(out, payload, sizeof(payload)) == 0);
    assert(alpha_frame_encode(payload, 65, frame) == 0);

    /* Arbitrary chunk boundaries, garbage prefixes, bad CRC, and a header
     * claiming an oversized body must all recover to the next valid frame. */
    alpha_frame_parser_t parser;
    alpha_frame_parser_init(&parser);
    uint8_t size = 0;
    uint8_t bad[] = {0x00, 0x00, 0xff, 0xff, 0x41, 0xa8};
    for (size_t i = 0; i < sizeof(bad); ++i) {
        assert(!alpha_frame_feed(&parser, bad[i], out, &size));
    }
    memcpy(frame, golden, sizeof(golden));
    frame[8] ^= 0x80;
    for (size_t i = 0; i < sizeof(golden); ++i) {
        assert(!alpha_frame_feed(&parser, frame[i], out, &size));
    }
    unsigned found = 0;
    for (size_t i = 0; i < sizeof(golden); ++i) {
        found += alpha_frame_feed(&parser, golden[i], out, &size);
    }
    assert(found == 1 && size == sizeof(payload));
    assert(memcmp(out, payload, sizeof(payload)) == 0 && parser.rejected != 0);

    uint8_t full[ALPHA_FRAME_PAYLOAD_MAX];
    for (unsigned i = 0; i < sizeof(full); ++i) {
        full[i] = (uint8_t)(i * 47);
    }
    assert(alpha_frame_encode(full, sizeof(full), frame) == ALPHA_FRAME_MAX);
    assert(decode(frame, ALPHA_FRAME_MAX, out) == sizeof(full));
    assert(memcmp(out, full, sizeof(full)) == 0);
    assert(alpha_frame_encode(NULL, 0, frame) == ALPHA_FRAME_HEADER_SIZE);
    assert(decode(frame, ALPHA_FRAME_HEADER_SIZE, out) == 0);
}

static void test_handshake_retry_and_echo(void) {
    static const uint8_t golden_handshake[] = {
        0x6b, 0x3e, 0x94, 0xc1, 0x24, 0xa8,
        0x7c, 0x31, 1, 0, 0, 0, 0x10, 0, 0xb8, 0x0b, 0x28, 0,
        0x50, 0x46, 0xa0, 0, 0x7f, 0xff, 0xff, 0xff,
        'M', 'I', 'S', 'T', 'E', 'L', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    };
    alpha_bt_t bt;
    uint8_t frame[ALPHA_FRAME_MAX], first[ALPHA_FRAME_MAX];
    uint8_t body[ALPHA_FRAME_PAYLOAD_MAX];
    uint8_t key = 4;
    alpha_bt_init(&bt, 100);
    assert(alpha_bt_submit_keyboard(&bt, 0, &key, 1) == ALPHA_BT_OK);
    assert(alpha_bt_next_frame(&bt, 0, first) == sizeof(golden_handshake));
    assert(memcmp(first, golden_handshake, sizeof(golden_handshake)) == 0);
    assert(alpha_bt_next_frame(&bt, 99, frame) == 0);
    assert(alpha_bt_next_frame(&bt, 100, frame) == sizeof(golden_handshake));
    assert(memcmp(frame, first, sizeof(golden_handshake)) == 0);
    assert(bt.retransmissions == 1 && !bt.initialized && bt.count == 1);
    status(&bt, 99, 1, 2, 101); /* unrelated status must not consume pending input */
    assert(!bt.initialized && bt.count == 1);
    assert(alpha_bt_next_frame(&bt, 101, frame) == 20);
    assert(decode(frame, 20, body) == 14 && body[1] == 0x34 && body[5] == 2);
    status(&bt, 1, 4, 2, 102);
    assert(!bt.initialized && alpha_bt_keyboard_leds(&bt) == 2);
    assert(alpha_bt_next_frame(&bt, 102, frame) == 20);
    /* Resume must precede already queued input, retry identically, and get
     * its own ACK. A status echo itself never needs an ACK. */
    assert(alpha_bt_next_frame(&bt, 103, frame) == 10);
    assert(decode(frame, 10, body) == 4 && body[1] == 0x40 && body[2] == 2);
    memcpy(first, frame, 10);
    assert(alpha_bt_next_frame(&bt, 203, frame) == 10);
    assert(memcmp(frame, first, 10) == 0 && bt.count == 1);
    status(&bt, 1, 4, 2, 204);
    assert(!bt.initialized && bt.count == 1);
    status(&bt, 2, 4, 2, 205);
    assert(bt.initialized);
    assert(alpha_bt_next_frame(&bt, 205, frame) == 20);
    assert(alpha_bt_next_frame(&bt, 206, frame) == 12);
    assert(decode(frame, 12, body) == 6);
    assert(body[1] == 0x35 && body[2] == 3 && body[3] == 1);
    assert(body[4] == 4 && body[5] == 0x80 && bt.count == 1);
    memcpy(first, frame, 12);
    assert(alpha_bt_next_frame(&bt, 306, frame) == 12);
    assert(memcmp(frame, first, 12) == 0);
    status(&bt, 2, 4, 2, 307);
    assert(bt.count == 1); /* old ACK does not drop a key */
    status(&bt, 3, 4, 2, 308);
    assert(bt.count == 0 && bt.pending_size == 0);
    status(&bt, 3, 4, 2, 309); /* duplicate ACK remains harmless */
    assert(bt.count == 0);
}

static void test_delta_queue_and_control(void) {
    alpha_bt_t bt;
    uint8_t frame[ALPHA_FRAME_MAX], body[ALPHA_FRAME_PAYLOAD_MAX];
    const uint8_t keys[] = {4, 4, 5, 0};
    ready(&bt);
    assert(alpha_bt_submit_keyboard(&bt, 2, keys, sizeof(keys)) == ALPHA_BT_OK);
    assert(bt.count == 3); /* deduplicated A, B, Left Shift */
    assert(alpha_bt_submit_keyboard(&bt, 2, keys, sizeof(keys)) == ALPHA_BT_OK);
    assert(bt.count == 3);
    assert(alpha_bt_submit_consumer(&bt, 0x00e9) == ALPHA_BT_OK);
    assert(alpha_bt_submit_system(&bt, 0x82) == ALPHA_BT_OK);
    assert(alpha_bt_submit_consumer(&bt, 0xdead) == ALPHA_BT_UNSUPPORTED);
    assert(bt.count == 5);
    assert(alpha_bt_select_slot(&bt, 2) == ALPHA_BT_OK);
    assert(bt.count == 11 && bt.modifiers == 0 && bt.consumer_code == 0);
    size_t length = alpha_bt_next_frame(&bt, 10, frame);
    assert(decode(frame, length, body) == 24 && body[3] == 10);
    /* The last record is a release; select-slot stays behind it in the queue. */
    assert(body[22] == 0xea && body[23] == 0);
    status(&bt, body[2], 4, 0, 11);
    assert(alpha_bt_next_frame(&bt, 11, frame) == 20);
    length = alpha_bt_next_frame(&bt, 12, frame);
    assert(decode(frame, length, body) == 4 && body[1] == 0xc2);
    status(&bt, body[2], 3, 0, 13);
    assert(bt.count == 0 && !alpha_bt_connected(&bt));
    assert(alpha_bt_select_slot(&bt, 3) == ALPHA_BT_BAD_ARGUMENT);

    /* Queue backpressure must preserve the last report for a later retry. */
    ready(&bt);
    uint8_t key = 4;
    for (unsigned i = 0; i < ALPHA_BT_QUEUE_CAPACITY; ++i) {
        assert(alpha_bt_submit_keyboard(&bt, 0, &key, i % 2 == 0 ? 1 : 0) == ALPHA_BT_OK);
    }
    assert(bt.count == ALPHA_BT_QUEUE_CAPACITY);
    assert(alpha_bt_submit_keyboard(&bt, 0, &key, 1) == ALPHA_BT_QUEUE_FULL);
    assert(bt.keys[0] == 0 && bt.count == ALPHA_BT_QUEUE_CAPACITY);
    assert(alpha_bt_pair_current_slot(&bt) == ALPHA_BT_QUEUE_FULL);
}

static void test_sequence_and_clock_wrap(void) {
    alpha_bt_t bt;
    uint8_t frame[ALPHA_FRAME_MAX], first[ALPHA_FRAME_MAX], body[ALPHA_FRAME_PAYLOAD_MAX];
    ready(&bt);
    bt.sequence = 255;
    uint8_t key = 4;
    assert(alpha_bt_submit_keyboard(&bt, 0, &key, 1) == ALPHA_BT_OK);
    size_t length = alpha_bt_next_frame(&bt, UINT32_MAX - 50u, first);
    assert(decode(first, length, body) == 6 && body[2] == 0);
    assert(alpha_bt_next_frame(&bt, 48, frame) == 0);
    assert(alpha_bt_next_frame(&bt, 49, frame) == length);
    assert(memcmp(first, frame, length) == 0);
    status(&bt, 0, 4, 0, 50);
    assert(bt.count == 0);
}

static void test_sleep_resume_keeps_taps(void) {
    alpha_bt_t bt;
    uint8_t frame[ALPHA_FRAME_MAX], body[ALPHA_FRAME_PAYLOAD_MAX], key = 4;
    ready(&bt);
    status(&bt, 2, 0, 0, 10);
    alpha_bt_wake_on_input(&bt);
    assert(alpha_bt_submit_keyboard(&bt, 0, &key, 1) == ALPHA_BT_OK);
    assert(alpha_bt_submit_keyboard(&bt, 0, NULL, 0) == ALPHA_BT_OK);
    assert(alpha_bt_next_frame(&bt, 10, frame) == 20);
    assert(alpha_bt_next_frame(&bt, 11, frame) == 10);
    assert(decode(frame, 10, body) == 4 && body[1] == 0x40);
    uint8_t sequence = body[2];
    status(&bt, sequence, 3, 0, 12);
    assert(alpha_bt_next_frame(&bt, 12, frame) == 20);
    assert(alpha_bt_next_frame(&bt, 13, frame) == 0 && bt.count == 2);
    status(&bt, sequence, 4, 0, 14);
    assert(alpha_bt_next_frame(&bt, 14, frame) == 20);
    assert(alpha_bt_next_frame(&bt, 15, frame) == 14);
    assert(decode(frame, 14, body) == 8 && body[1] == 0x35);
    assert(body[4] == 4 && body[5] == 0x80 && body[6] == 4 && body[7] == 0);
    uint8_t input_sequence = body[2];
    status(&bt, input_sequence, 0, 0, 16);
    assert(bt.count == 2); /* offline transport ACK cannot discard wake tap */
    assert(alpha_bt_next_frame(&bt, 16, frame) == 20);
    assert(alpha_bt_next_frame(&bt, 17, frame) == 10);
    assert(decode(frame, 10, body) == 4 && body[1] == 0x40);
    status(&bt, body[2], 3, 0, 18);
    assert(bt.count == 2); /* automatic retry needed no second physical key */
    // Explicit slot selection replaces offline input, after the wake ACK.
    assert(alpha_bt_submit_keyboard(&bt, 0, &key, 1) == ALPHA_BT_OK);
    assert(alpha_bt_select_slot(&bt, 2) == ALPHA_BT_OK);
    assert(bt.count == 1); /* offline typing is not sent to a different slot */
    alpha_bt_set_battery(&bt, 47);
    assert(alpha_bt_next_frame(&bt, 17, frame) == 20);
    assert(decode(frame, 20, body) == 14 && body[4] == 47);
}

int main(void) {
    test_crc_and_framing();
    test_handshake_retry_and_echo();
    test_delta_queue_and_control();
    test_sequence_and_clock_wrap();
    test_sleep_resume_keeps_taps();
    puts("PASS: CRC/frame recovery, initialization, retries/ACKs, status echo,");
    puts("      report deltas, controls, backpressure, sequence and clock wrap.");
    return 0;
}
