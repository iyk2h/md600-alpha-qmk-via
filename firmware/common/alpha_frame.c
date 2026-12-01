#include "alpha_frame.h"

#include <string.h>

static uint16_t get16(const uint8_t *p) {
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

static void put16(uint8_t *p, uint16_t value) {
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
}

uint16_t alpha_crc16(const uint8_t *bytes, size_t size) {
    uint16_t crc = 0;
    for (size_t i = 0; i < size; ++i) {
        crc ^= (uint16_t)((uint16_t)bytes[i] << 8);
        for (unsigned bit = 0; bit < 8; ++bit) {
            crc = (uint16_t)((crc & 0x8000u) ?
                            ((uint32_t)crc << 1) ^ 0x1021u :
                            (uint32_t)crc << 1);
        }
    }
    return crc;
}

size_t alpha_frame_encode(const uint8_t *payload, size_t size,
                          uint8_t frame[ALPHA_FRAME_MAX]) {
    if (size > ALPHA_FRAME_PAYLOAD_MAX || (size != 0 && payload == NULL) ||
        frame == NULL) {
        return 0;
    }
    put16(frame + 4, (uint16_t)(0xa800u | size));
    if (size != 0) {
        memmove(frame + ALPHA_FRAME_HEADER_SIZE, payload, size);
    }
    uint16_t crc = alpha_crc16(frame + 4, size + 2);
    put16(frame, crc);
    put16(frame + 2, (uint16_t)~crc);
    return size + ALPHA_FRAME_HEADER_SIZE;
}

void alpha_frame_parser_init(alpha_frame_parser_t *parser) {
    memset(parser, 0, sizeof(*parser));
}

static void discard(alpha_frame_parser_t *parser, uint8_t count) {
    parser->used = (uint8_t)(parser->used - count);
    memmove(parser->bytes, parser->bytes + count, parser->used);
}

bool alpha_frame_feed(alpha_frame_parser_t *parser, uint8_t byte,
                      uint8_t out[ALPHA_FRAME_PAYLOAD_MAX], uint8_t *size) {
    parser->bytes[parser->used++] = byte;
    while (parser->used >= ALPHA_FRAME_HEADER_SIZE) {
        const uint16_t crc = get16(parser->bytes);
        const uint16_t inverse = get16(parser->bytes + 2);
        const uint16_t header = get16(parser->bytes + 4);
        const uint16_t length = (uint16_t)(header & 0x07ffu);
        if ((uint16_t)(crc ^ inverse) != 0xffffu ||
            (header & 0xf800u) != 0xa800u || length > ALPHA_FRAME_PAYLOAD_MAX) {
            ++parser->rejected;
            discard(parser, 1);
            continue;
        }
        const uint8_t total = (uint8_t)(length + ALPHA_FRAME_HEADER_SIZE);
        if (parser->used < total) {
            return false;
        }
        if (alpha_crc16(parser->bytes + 4, length + 2u) != crc) {
            ++parser->rejected;
            discard(parser, 1);
            continue;
        }
        memcpy(out, parser->bytes + ALPHA_FRAME_HEADER_SIZE, length);
        *size = (uint8_t)length;
        discard(parser, total);
        return true;
    }
    return false;
}
