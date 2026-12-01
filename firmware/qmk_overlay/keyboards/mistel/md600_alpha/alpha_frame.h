#ifndef MD600_ALPHA_FRAME_H
#define MD600_ALPHA_FRAME_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* Recovered independently from the official MD600 Alpha L and Nordic images.
 * No stock program code is linked. See bluetooth/FINDINGS.md for evidence. */
#define ALPHA_FRAME_PAYLOAD_MAX 64u
#define ALPHA_FRAME_HEADER_SIZE 6u
#define ALPHA_FRAME_MAX (ALPHA_FRAME_PAYLOAD_MAX + ALPHA_FRAME_HEADER_SIZE)

typedef struct {
    uint8_t bytes[ALPHA_FRAME_MAX];
    uint8_t used;
    uint32_t rejected;
} alpha_frame_parser_t;

uint16_t alpha_crc16(const uint8_t *bytes, size_t size);
size_t alpha_frame_encode(const uint8_t *payload, size_t size,
                          uint8_t frame[ALPHA_FRAME_MAX]);
void alpha_frame_parser_init(alpha_frame_parser_t *parser);
/* Feed one UART byte. Returns a verified payload in out when true.
 * Single-threaded API: call from the foreground after draining the RX FIFO. */
bool alpha_frame_feed(alpha_frame_parser_t *parser, uint8_t byte,
                      uint8_t out[ALPHA_FRAME_PAYLOAD_MAX], uint8_t *size);

#endif
