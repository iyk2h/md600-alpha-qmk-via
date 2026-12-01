/* Narrow native integration test of the actual experimental split adapter.
 * No device I/O. The UART shim controls task-level byte availability and
 * deliberately makes short/zero writes. This protocol replaces both halves.
 *
 * From research/md600-alpha/firmware:
 * cc -std=c11 -Wall -Wextra -Werror -DFAST_TIMER_T_SIZE=32 \
 *   -DALPHA_BUILD_LEFT -DALPHA_SPLIT_PERIOD_MS=2 -DALPHA_SPLIT_TIMEOUT_MS=100 \
 *   -Itests/shim -Icommon -isystem ../qmk_reference/platforms \
 *   tests/test_link.c common/alpha_frame.c -o /tmp/md600_link_left
 * Repeat with ALPHA_BUILD_RIGHT for the transmitter test.
 */

#include "alpha_uart.h"
#include "alpha_frame.h"
#include "alpha_matrix.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

SerialDriver SD0;
static uint32_t mock_time;
static uint8_t mock_rx[8192], mock_tx[8192];
static size_t mock_rx_size, mock_rx_offset, mock_rx_available;
static size_t mock_tx_size, mock_write_limit = ALPHA_FRAME_MAX;
static unsigned mock_read_calls, mock_write_calls, mock_init_calls;
static bool mock_zero_writes;
static unsigned checks, failures;
static unsigned delayed_crc_recoveries;
static const uint8_t right_masks[8] = {15, 15, 15, 15, 15, 15, 31, 31};
static const uint8_t held_rows[8] = {1, 2, 4, 8, 3, 6, 16, 17};
static const uint8_t zero_rows[8] = {0};

uint32_t timer_read32(void) { return mock_time; }
void alpha_uart_split_init(void) { ++mock_init_calls; }

bool alpha_uart_read(SerialDriver *driver, uint8_t *byte) {
    assert(driver == &SD0);
    ++mock_read_calls;
    if (mock_rx_offset >= mock_rx_available) return false;
    assert(mock_rx_offset < mock_rx_size);
    *byte = mock_rx[mock_rx_offset++];
    return true;
}

size_t alpha_uart_write(SerialDriver *driver, const uint8_t *bytes, size_t size) {
    assert(driver == &SD0);
    ++mock_write_calls;
    if (mock_zero_writes && mock_write_calls % 3 == 0) return 0;
    size_t written = size < mock_write_limit ? size : mock_write_limit;
    assert(mock_tx_size + written <= sizeof(mock_tx));
    memcpy(mock_tx + mock_tx_size, bytes, written);
    mock_tx_size += written;
    return written;
}

uint8_t alpha_matrix_populated_mask(alpha_side_t side, uint8_t row) {
    assert(side == ALPHA_SIDE_RIGHT && row < 8);
    return right_masks[row];
}

/* Including the production source keeps the shim's SD0 declaration local
 * to this test, without changing the shared HAL shim used by other tests. */
#include "alpha_link.c"

#define CHECK(condition, message) do { \
    ++checks; \
    if (!(condition)) { ++failures; fprintf(stderr, "FAIL: %s (%s:%d)\n", \
                                           message, __FILE__, __LINE__); } \
} while (0)

#ifdef ALPHA_BUILD_LEFT
static void rows_equal(const uint8_t expected[8], const char *message) {
    uint8_t actual[8];
    alpha_link_remote(actual);
    CHECK(memcmp(actual, expected, 8) == 0, message);
}
#endif

static void empty_rx(void) {
    mock_rx_size = mock_rx_offset = mock_rx_available = 0;
}

#ifdef ALPHA_BUILD_LEFT
static void queue_bytes(const uint8_t *bytes, size_t size) {
    assert(mock_rx_offset == mock_rx_size);
    assert(size <= sizeof(mock_rx));
    memcpy(mock_rx, bytes, size);
    mock_rx_size = size;
    mock_rx_offset = mock_rx_available = 0;
}

static void receive_chunk(size_t count) {
    assert(mock_rx_available + count <= mock_rx_size);
    mock_rx_available += count;
    alpha_link_task(zero_rows);
}

static size_t encode_snapshot(const uint8_t rows[8], uint8_t frame[ALPHA_FRAME_MAX]) {
    uint8_t payload[12] = {0xac, 0x52, 1, 7};
    memcpy(payload + 4, rows, 8);
    return alpha_frame_encode(payload, sizeof(payload), frame);
}

static void receive_snapshot(const uint8_t rows[8]) {
    uint8_t frame[ALPHA_FRAME_MAX];
    size_t count = encode_snapshot(rows, frame);
    queue_bytes(frame, count);
    receive_chunk(count);
}
#endif

static void clean_case(void) {
    /* Expire any old state independently of init, so the tests can expose
     * an init bug without making subsequent cases depend on that bug. */
    empty_rx();
    mock_time += 1000;
    alpha_link_task(zero_rows);
    alpha_link_init();
    mock_time += ALPHA_SPLIT_PERIOD_MS;
    empty_rx();
    mock_tx_size = mock_write_calls = mock_read_calls = 0;
}

#ifdef ALPHA_BUILD_LEFT
static void test_chunk_boundaries(void) {
    uint8_t frame[ALPHA_FRAME_MAX];
    size_t count = encode_snapshot(held_rows, frame);
    for (size_t split = 1; split < count; ++split) {
        clean_case();
        queue_bytes(frame, count);
        receive_chunk(split);
        rows_equal(zero_rows, "partial frame must not update remote keys");
        receive_chunk(count - split);
        rows_equal(held_rows, "all header/payload split boundaries must decode");
    }
    clean_case();
    queue_bytes(frame, count);
    for (size_t i = 0; i < count; ++i) {
        receive_chunk(1);
        if (i + 1 < count) rows_equal(zero_rows, "bytewise incomplete frame ignored");
    }
    rows_equal(held_rows, "bytewise complete frame decoded");

    /* A large noisy backlog is bounded per task, then resynchronizes. */
    clean_case();
    uint8_t noise[256 + ALPHA_FRAME_MAX];
    memset(noise, 0x55, 256);
    memcpy(noise + 256, frame, count);
    queue_bytes(noise, 256 + count);
    mock_rx_available = mock_rx_size;
    alpha_link_task(zero_rows);
    CHECK(mock_rx_offset == 128, "one task drains at most 128 UART bytes");
    rows_equal(zero_rows, "noise cannot create a remote key state");
    alpha_link_task(zero_rows);
    alpha_link_task(zero_rows);
    rows_equal(held_rows, "parser recovers after bounded noise drain");
}

static void test_crc(void) {
    uint8_t frame[ALPHA_FRAME_MAX], bad[ALPHA_FRAME_MAX];
    size_t count = encode_snapshot(zero_rows, frame);
    for (size_t index = 0; index < count; ++index) {
        for (unsigned bit = 0; bit < 8; ++bit) {
            clean_case();
            receive_snapshot(held_rows);
            memcpy(bad, frame, count);
            bad[index] ^= (uint8_t)(1u << bit);
            mock_time += 50;
            queue_bytes(bad, count);
            receive_chunk(count);
            rows_equal(held_rows, "one-bit corrupt frame must not change keys");
            mock_time += 51;
            alpha_link_task(zero_rows);
            rows_equal(zero_rows, "corrupt frame must not renew the timeout");
            receive_snapshot(held_rows);
            /* A corrupt but plausible length can leave a candidate header
             * waiting for its claimed bytes. One more fixed-size snapshot
             * resolves every single-bit corruption of this 18-byte frame. */
            uint8_t recovered[8];
            alpha_link_remote(recovered);
            if (memcmp(recovered, held_rows, 8) != 0) {
                ++delayed_crc_recoveries;
                receive_snapshot(held_rows);
            }
            rows_equal(held_rows, "valid snapshots recover after bounded corrupt-length lookahead");
        }
    }
}

static void test_snapshot_masks(void) {
    for (unsigned row = 0; row < 8; ++row) {
        for (unsigned bit = 0; bit < 8; ++bit) {
            if ((right_masks[row] & (1u << bit)) != 0) continue;
            clean_case();
            receive_snapshot(held_rows);
            uint8_t illegal[8] = {0};
            illegal[row] = (uint8_t)(1u << bit);
            mock_time += 50;
            receive_snapshot(illegal); /* Valid CRC, invalid physical key. */
            rows_equal(held_rows, "unpopulated position must reject the full snapshot");
            mock_time += 51;
            alpha_link_task(zero_rows);
            rows_equal(zero_rows, "invalid mask must not renew timeout");
        }
    }
    clean_case();
    receive_snapshot(right_masks);
    rows_equal(right_masks, "all populated right-side positions are accepted");
    receive_snapshot(zero_rows);
    rows_equal(zero_rows, "an explicit all-up snapshot releases keys immediately");

    for (unsigned field = 0; field < 4; ++field) {
        clean_case();
        receive_snapshot(held_rows);
        uint8_t payload[13] = {0xac, 0x52, 1, 8};
        size_t length = 12;
        if (field < 3) payload[field] ^= 1;
        else length = 13;
        uint8_t frame[ALPHA_FRAME_MAX];
        size_t count = alpha_frame_encode(payload, length, frame);
        queue_bytes(frame, count);
        receive_chunk(count);
        rows_equal(held_rows, "wrong magic/version/length must be ignored");
    }
}

static void test_timeout(bool wrap) {
    clean_case();
    mock_time = wrap ? UINT32_MAX - 49u : 100000u;
    receive_snapshot(held_rows);
    mock_time += 99;
    alpha_link_task(zero_rows);
    rows_equal(held_rows, "held state remains valid at 99ms");
    mock_time += 1;
    alpha_link_task(zero_rows);
    rows_equal(zero_rows, wrap ? "100ms timeout releases across uint32 wrap" :
                               "100ms timeout releases at its boundary");
    mock_time += 1;
    alpha_link_task(zero_rows);
    rows_equal(zero_rows, "state is released beyond timeout");
}

static void test_reinitialization(void) {
    clean_case();
    receive_snapshot(held_rows);
    alpha_link_init();
    rows_equal(zero_rows, "link initialization must clear stale remote keys");
    uint8_t frame[ALPHA_FRAME_MAX];
    size_t count = encode_snapshot(held_rows, frame);
    queue_bytes(frame, count);
    receive_chunk(8);
    alpha_link_init();
    receive_chunk(count - 8);
    rows_equal(zero_rows, "reinit must discard an incomplete packet");
}
#endif

#ifdef ALPHA_BUILD_RIGHT
static unsigned decode_transmitted(uint8_t payloads[64][ALPHA_FRAME_PAYLOAD_MAX], uint8_t lengths[64]) {
    alpha_frame_parser_t reader;
    alpha_frame_parser_init(&reader);
    unsigned count = 0;
    for (size_t i = 0; i < mock_tx_size; ++i) {
        assert(count < 64);
        if (alpha_frame_feed(&reader, mock_tx[i], payloads[count], &lengths[count])) ++count;
    }
    CHECK(reader.used == 0, "transmitted stream ends at a complete frame");
    CHECK(reader.rejected == 0, "short/zero writes do not interleave snapshots");
    return count;
}

static void test_right_short_writes(void) {
    clean_case();
    mock_write_limit = 3;
    mock_zero_writes = true;
    uint8_t later_rows[8] = {2, 1, 8, 4, 6, 3, 17, 16};
    /* Start one held snapshot, then change local input while it is pending. */
    alpha_link_task(held_rows);
    for (unsigned i = 0; i < 17; ++i) {
        ++mock_time;
        alpha_link_task(later_rows);
    }
    uint8_t payloads[64][ALPHA_FRAME_PAYLOAD_MAX], lengths[64];
    unsigned count = decode_transmitted(payloads, lengths);
    CHECK(count == 2, "two whole snapshots delivered despite partial UART writes");
    if (count == 2) {
        CHECK(lengths[0] == 12 && lengths[1] == 12, "snapshot payload length is fixed");
        CHECK(memcmp(payloads[0] + 4, held_rows, 8) == 0, "pending snapshot remains coherent");
        CHECK(memcmp(payloads[1] + 4, later_rows, 8) == 0, "next snapshot uses the latest rows");
        CHECK((uint8_t)(payloads[1][3] - payloads[0][3]) == 1, "snapshot sequence increments");
    }
}

static void test_right_reinitialization(void) {
    clean_case();
    mock_write_limit = 3;
    mock_zero_writes = false;
    alpha_link_task(held_rows);
    CHECK(mock_tx_size == 3, "first transfer deliberately stops mid-frame");
    alpha_link_init();
    mock_tx_size = mock_write_calls = 0;
    mock_write_limit = ALPHA_FRAME_MAX;
    mock_time += ALPHA_SPLIT_PERIOD_MS;
    alpha_link_task(zero_rows);
    uint8_t payloads[64][ALPHA_FRAME_PAYLOAD_MAX], lengths[64];
    unsigned count = decode_transmitted(payloads, lengths);
    CHECK(count == 1, "reinitialized transmitter starts at a frame boundary");
    if (count == 1) CHECK(memcmp(payloads[0] + 4, zero_rows, 8) == 0,
                          "reinitialized transmitter discards stale pending keys");
}
#endif

int main(void) {
    alpha_link_init();
#ifdef ALPHA_BUILD_LEFT
    test_chunk_boundaries();
    test_crc();
    test_snapshot_masks();
    test_timeout(false);
    test_timeout(true);
    test_reinitialization();
#endif
#ifdef ALPHA_BUILD_RIGHT
    test_right_short_writes();
    test_right_reinitialization();
#endif
    printf("split adapter checks: %u; failures: %u; UART init calls: %u\n",
           checks, failures, mock_init_calls);
    printf("corrupt-length cases requiring one extra snapshot: %u\n", delayed_crc_recoveries);
    return failures != 0;
}
