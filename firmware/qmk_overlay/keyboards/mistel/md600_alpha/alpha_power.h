#ifndef MD600_ALPHA_POWER_H
#define MD600_ALPHA_POWER_H

#include <stdbool.h>

/* Left half only. Reproduces the observed active GPIO configuration of
 * PB11, PB13, PA11 and PC1, and the released run-state of PA15.
 * Call after halInit(). Matrix, UART, split and RGB pins are not touched.
 * The physical role of these auxiliary controls has not been established.
 */
void alpha_stock_aux_init(void);

/* PA15 uses an open-drain low latch: output direction asserts LOW, input
 * direction releases the line. These operations are observed in the stock
 * periodic task at 0x627E and 0x628A. No pulse timing or automatic policy
 * is supplied here because the underlying stock state machine is not yet
 * fully reproduced. Call only after alpha_stock_aux_init().
 */
void alpha_stock_aux_request_set(bool asserted);
bool alpha_stock_aux_request_is_low(void);

#endif
