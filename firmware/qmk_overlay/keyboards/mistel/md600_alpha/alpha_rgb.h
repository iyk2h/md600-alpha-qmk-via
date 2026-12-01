/* SPDX-License-Identifier: GPL-2.0-or-later */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define ALPHA_RGB_LED_COUNT 64u
#define ALPHA_RGB_LEFT_COUNT 30u
#define ALPHA_RGB_RIGHT_COUNT 34u
#define ALPHA_RGB_BANKS 8u
#define ALPHA_RGB_CHANNELS 16u
#define ALPHA_RGB_REMOTE_PACKET_SIZE 57u

/* Foreground-only ownership: these calls bracket alpha_matrix_read().
 * They must not be called from an independent RGB interrupt. */
void alpha_rgb_before_scan(void);
void alpha_rgb_after_scan(void);
void alpha_rgb_set_suspended(bool suspended);

/* Bodies for the existing CRC-checked inter-half framing. The left sender
 * must finish a returned packet before requesting another packet. The
 * receiver commits only a complete, ordered two-packet RGB snapshot. */
uint8_t alpha_rgb_next_remote_packet(uint8_t out[64]);
bool alpha_rgb_receive_remote_packet(const uint8_t *data, uint8_t length);

/* Pure conversion and waveform functions are exposed for independent
 * comparison against execution of the original stock instructions. */
void alpha_rgb_pack_channels(bool right, const uint8_t *rgb,
                             uint16_t channels[ALPHA_RGB_BANKS * ALPHA_RGB_CHANNELS]);
void alpha_rgb_serial_command(uint8_t pulses);
void alpha_rgb_serial_bank(const uint16_t channels[16], uint8_t *configuration_countdown);
