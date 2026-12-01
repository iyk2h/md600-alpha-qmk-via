/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_link.h"
#include "alpha_frame.h"
#include "alpha_matrix.h"
#include "alpha_uart.h"
#include "timer.h"
#ifdef RGB_MATRIX_ENABLE
#include "alpha_rgb.h"
#endif
#include <string.h>

static alpha_frame_parser_t parser;
static uint8_t remote[8];
static uint32_t last_received;
static bool valid;
static uint8_t tx[ALPHA_FRAME_MAX];
static size_t tx_size, tx_offset;
#ifdef ALPHA_BUILD_RIGHT
static uint8_t sequence;
static uint32_t last_sent;
#endif

void alpha_link_init(void) {
    alpha_frame_parser_init(&parser);
    memset(remote, 0, sizeof(remote));
    valid = false;
    last_received = 0;
    tx_size = tx_offset = 0;
#ifdef ALPHA_BUILD_RIGHT
    sequence = 0;
    last_sent = 0;
#endif
    alpha_uart_split_init();
}

void alpha_link_task(const uint8_t local_rows[8]) {
    const uint32_t now = timer_read32();
    uint8_t byte, body[ALPHA_FRAME_PAYLOAD_MAX], length;
    // Bounded drain prevents an electrically noisy link starving the matrix.
    for (unsigned i = 0; i < 128 && alpha_uart_read(&SD0, &byte); ++i) {
        if (alpha_frame_feed(&parser, byte, body, &length)) {
#ifdef ALPHA_BUILD_LEFT
            if (length == 12 && body[0] == 0xAC && body[1] == 0x52 && body[2] == 1) {
                bool populated = true;
                for (uint8_t row = 0; row < 8; ++row) {
                    if (body[row + 4] & (uint8_t)~alpha_matrix_populated_mask(ALPHA_SIDE_RIGHT, row)) {
                        populated = false;
                    }
                }
                if (populated) {
                    memcpy(remote, body + 4, 8);
                    last_received = now;
                    valid = true;
                }
            }
#elif defined(RGB_MATRIX_ENABLE)
            (void)alpha_rgb_receive_remote_packet(body, length);
#endif
        }
    }
#ifdef ALPHA_BUILD_RIGHT
    if (tx_offset == tx_size && (uint32_t)(now - last_sent) >= ALPHA_SPLIT_PERIOD_MS) {
        uint8_t snapshot[12] = {0xAC, 0x52, 1, ++sequence};
        memcpy(snapshot + 4, local_rows, 8);
        tx_size = alpha_frame_encode(snapshot, sizeof(snapshot), tx);
        tx_offset = 0;
        last_sent = now;
    }
#else
    (void)local_rows;
#ifdef RGB_MATRIX_ENABLE
    if (tx_offset == tx_size) {
        uint8_t rgb[ALPHA_FRAME_PAYLOAD_MAX];
        uint8_t rgb_length = alpha_rgb_next_remote_packet(rgb);
        if (rgb_length) {
            tx_size = alpha_frame_encode(rgb, rgb_length, tx);
            tx_offset = 0;
        }
    }
#endif
#endif
    if (tx_offset < tx_size) {
        tx_offset += alpha_uart_write(&SD0, tx + tx_offset, tx_size - tx_offset);
    }
    if (valid && (uint32_t)(now - last_received) >= ALPHA_SPLIT_TIMEOUT_MS) {
        // A removed inter-half cable must not leave modifiers or keys held.
        memset(remote, 0, sizeof(remote));
        valid = false;
    }
}

void alpha_link_remote(uint8_t remote_rows[8]) {
    memcpy(remote_rows, remote, 8);
}
