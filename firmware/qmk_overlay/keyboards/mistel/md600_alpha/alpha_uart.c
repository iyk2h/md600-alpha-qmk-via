/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "alpha_uart.h"

static const SerialConfig serial_config = {.speed = 500000};

void alpha_uart_split_init(void) {
    // Both stock images configure USART0 on PB0 TX and PB1 RX.
    GPIOB->SRR = 1u;
    palSetPadMode(GPIOB, 0, PAL_MODE_OUTPUT_PUSHPULL | PAL_MODE_HT32_AF(6));
    palSetPadMode(GPIOB, 1, PAL_MODE_INPUT | PAL_MODE_HT32_AF(6));
    sdStart(&SD0, &serial_config);
}

void alpha_uart_bt_init(void) {
#ifdef ALPHA_BUILD_LEFT
    // L stock UART index1: USART1, TX PB15, RX PC0; Nordic is 500 kbaud.
    GPIOB->SRR = 1u << 15;
    palSetPadMode(GPIOB, 15, PAL_MODE_OUTPUT_PUSHPULL | PAL_MODE_HT32_AF(6));
    palSetPadMode(GPIOC, 0, PAL_MODE_INPUT | PAL_MODE_HT32_AF(6));
    sdStart(&SD1, &serial_config);
#endif
}

size_t alpha_uart_write(SerialDriver *driver, const uint8_t *bytes, size_t length) {
    return sdWriteTimeout(driver, bytes, length, TIME_IMMEDIATE);
}

bool alpha_uart_read(SerialDriver *driver, uint8_t *byte) {
    return sdReadTimeout(driver, byte, 1, TIME_IMMEDIATE) == 1;
}
