/* Narrow integration test of the real QMK adapter with a minimal QMK/HAL
 * shim. UART writes deliberately return 0 or only 3 bytes. No device I/O. */
#include "bluetooth.h"
#include "connection.h"
#include "alpha_bluetooth.h"
#include "alpha_uart.h"
#include "alpha_frame.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

SerialDriver SD1;
static uint32_t clock_ms;
static connection_host_t selected = CONNECTION_HOST_BLUETOOTH;
static uint8_t inbound[ALPHA_FRAME_MAX];
static size_t inbound_size, inbound_offset;
static uint8_t transmitted[4096];
static size_t transmitted_size;
static unsigned write_calls;

uint32_t timer_read32(void) { return clock_ms; }
bool alpha_battery_percent(uint8_t *percent) { (void)percent; return false; }
connection_host_t connection_get_host(void) { return selected; }
void alpha_uart_bt_init(void) {}

bool alpha_uart_read(SerialDriver *driver, uint8_t *byte) {
    assert(driver == &SD1);
    if (inbound_offset == inbound_size) return false;
    *byte = inbound[inbound_offset++];
    return true;
}

size_t alpha_uart_write(SerialDriver *driver, const uint8_t *bytes, size_t size) {
    assert(driver == &SD1);
    ++write_calls;
    if (write_calls % 3 == 0) return 0;
    size_t written = size > 3 ? 3 : size;
    assert(transmitted_size + written <= sizeof(transmitted));
    memcpy(transmitted + transmitted_size, bytes, written);
    transmitted_size += written;
    return written;
}

static void poll(unsigned times) {
    for (unsigned i = 0; i < times; ++i) {
        bluetooth_task();
        ++clock_ms;
    }
}

static void ack(uint8_t seq, uint8_t state) {
    assert(inbound_offset == inbound_size);
    uint8_t payload[24] = {0x7c, 0x34};
    payload[2] = seq;
    payload[4] = 100;
    payload[8] = state;
    inbound_size = alpha_frame_encode(payload, sizeof(payload), inbound);
    inbound_offset = 0;
}

static unsigned packets(uint8_t payloads[16][64], uint8_t lengths[16]) {
    alpha_frame_parser_t parser;
    alpha_frame_parser_init(&parser);
    unsigned count = 0;
    for (size_t i = 0; i < transmitted_size; ++i) {
        assert(count < 16);
        if (alpha_frame_feed(&parser, transmitted[i], payloads[count], &lengths[count])) {
            ++count;
        }
    }
    assert(parser.used == 0); /* every queued byte was eventually written */
    assert(parser.rejected == 0); /* no partial-write interleaving/corruption */
    return count;
}

int main(void) {
    uint8_t payloads[16][64], lengths[16];
    bluetooth_init();
    poll(24);
    assert(packets(payloads, lengths) == 1);
    assert(lengths[0] == 36 && payloads[0][1] == 0x31 && payloads[0][2] == 1);
    ack(1, 4);
    poll(18);
    assert(!bluetooth_is_connected());
    assert(packets(payloads, lengths) == 3 && payloads[1][1] == 0x34);
    assert(lengths[2] == 4 && payloads[2][1] == 0x40 && payloads[2][2] == 2);
    ack(2, 4);
    poll(18);
    assert(bluetooth_is_connected());
    assert(packets(payloads, lengths) == 4 && payloads[3][1] == 0x34);

    /* Both edges occur before a single task call, as in a QMK tap macro. */
    report_keyboard_t report = {0};
    report.keys[0] = 4;
    bluetooth_send_keyboard(&report);
    report.keys[0] = 0;
    bluetooth_send_keyboard(&report);
    bluetooth_send_consumer(0xe9);
    bluetooth_send_consumer(0);
    bluetooth_send_system(0x82);
    bluetooth_send_system(0);
    poll(20);
    assert(packets(payloads, lengths) == 5);
    assert(lengths[4] == 16 && payloads[4][1] == 0x35 && payloads[4][3] == 6);
    static const uint8_t expected_events[] = {
        4, 0x80, 4, 0, 0xf6, 0x80, 0xf6, 0, 0xea, 0x80, 0xea, 0
    };
    assert(memcmp(payloads[4] + 4, expected_events, sizeof(expected_events)) == 0);
    ack(payloads[4][2], 4);
    poll(18);
    assert(packets(payloads, lengths) == 6 && payloads[5][1] == 0x34);

    assert(alpha_bluetooth_request(0xc1));
    assert(!alpha_bluetooth_request(0x60)); /* pending control is preserved */
    poll(12);
    assert(packets(payloads, lengths) == 7);
    assert(lengths[6] == 4 && payloads[6][1] == 0xc1);
    ack(payloads[6][2], 3);
    poll(18);
    assert(!bluetooth_is_connected());
    assert(packets(payloads, lengths) == 8 && payloads[7][1] == 0x34);

    /* A key can already be cached when the radio reconnects. Reconcile its
     * state even though QMK has continuously selected the Bluetooth output. */
    report.keys[0] = 4;
    bluetooth_send_keyboard(&report);
    poll(12);
    assert(packets(payloads, lengths) == 8); /* input waits for the link */
    ack(payloads[6][2], 4);
    poll(18);
    assert(bluetooth_is_connected());
    assert(packets(payloads, lengths) == 10 && payloads[8][1] == 0x34);
    assert(lengths[9] == 6 && payloads[9][1] == 0x35 && payloads[9][3] == 1);
    assert(payloads[9][4] == 4 && payloads[9][5] == 0x80);
    ack(payloads[9][2], 4);
    poll(18);
    assert(packets(payloads, lengths) == 12 && payloads[10][1] == 0x34);
    static const uint8_t reconcile_events[] = {4, 0, 4, 0x80};
    assert(lengths[11] == 8 && payloads[11][1] == 0x35 && payloads[11][3] == 2);
    assert(memcmp(payloads[11] + 4, reconcile_events, sizeof(reconcile_events)) == 0);
    ack(payloads[11][2], 4);
    poll(18);
    assert(packets(payloads, lengths) == 13 && payloads[12][1] == 0x34);

    /* Explicitly leaving Bluetooth releases the old host and clears the
     * desired report, so a later selection does not resurrect a held key. */
    selected = CONNECTION_HOST_USB;
    poll(12);
    assert(packets(payloads, lengths) == 14);
    assert(lengths[13] == 6 && payloads[13][4] == 4 && payloads[13][5] == 0);
    ack(payloads[13][2], 4);
    poll(18);
    assert(packets(payloads, lengths) == 15 && payloads[14][1] == 0x34);
    selected = CONNECTION_HOST_BLUETOOTH;
    poll(18);
    assert(packets(payloads, lengths) == 15);

    puts("PASS: QMK adapter retains same-task tap edges, handles short/zero UART writes,");
    puts("      waits for resume ACK, reconciles reconnects, and releases on output changes.");
    return 0;
}
