# Independent battery, idle, and wake review

Date: 2026-11-30. Reviewed `alpha_battery.c`, `alpha_battery_estimate.c`, `alpha_idle.c`, `alpha_idle_policy.c`, and Bluetooth wake handling. The review used the official left application and compiled production C. No keyboard or battery was measured.

## ADC setup: verified against executed stock instructions

The official left V1.02.06 payload, SHA-256 `8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213`, loads at `0x3200`. Executing its function `0x33E4` in Unicorn establishes the following register state:

| Register or pin | Stock value | Port behavior |
|---|---:|---|
| PA0 direction | Input | Matches |
| PA0 input buffer | Enabled | Matches |
| PA0 pulls | Both off | Matches |
| PA0 AF | 2 | Matches |
| CKCU APBCCR1 bit 24 | Enabled | Matches |
| CKCU ADCDIV | 6 | Matches; preserves unrelated fields |
| ADC conversion list `+0x04` | 0, channel 0 | Matches |
| ADC conversion control `+0x00` | 0 | Matches |
| ADC sample-time register `+0x20` | `0x10` | Matches |
| ADC trigger control `+0x70` | 1 | Matches |
| ADC interrupt enable `+0x80` | 4 | Port deliberately uses 0 |

The port polls raw cycle completion at `+0x84`, reads the low 12 bits of data register `+0x30`, and clears observed flags through `+0x8C`. It does not install stock IRQ8. The conversion start writes, `+0x00=0x82` and `+0x74=1`, match stock's run branch at `0x3406–0x340A`.

[Holtek's HT32F52342/52 datasheet, Table 3](https://www.holtek.com/webapi/116711/HT32F52342_52_Datasheetv160.pdf) assigns PA0 AF2 to ADC input 0. Indexed primary-source excerpts of the [HT32F52342/52 User Manual V1.40](https://www.holtek.com.tw/webapi/187531/HT32F52342_52_UserManual_v140.pdf), printed pages 197–198, describe raw completion status independently from interrupt enable. Its [Chinese register table, printed page 197](https://www.holtek.com.cn/webapi/187536/simHT32F52342_52_UserManual_v140.pdf) identifies raw status at `0x084` and clear at `0x08C`. The direct English manual download currently redirects to a missing-file page; a local file with a PDF suffix was HTML, so it was not treated as a successfully retrieved manual. The stock instruction trace remains the direct register-level evidence.

`test_battery_stock.py` cross-compiles the actual production C for Cortex-M0+, executes it in a second Unicorn instance, and compares the resulting configuration with the original stock initializer. It also checks conversion start, the 19/20 ms timeout boundary, sample acceptance, invalid-sample expiry after three consecutive errors, recovery, 32-bit time wrap, and preservation of unrelated GPIO/clock fields. Completion flags and sample values are injected into emulated memory. This establishes control-flow behavior, not analog performance.

Run from `research/md600-alpha`:

```sh
python3 firmware/notes/test_battery_stock.py
```

The successful result is recorded in `battery_stock_test_results.json`.

## Percentage: an estimate with explicit changes from stock

The stock filter update at `0x5FDA` is `accumulator = accumulator - (accumulator >> 13) + sample`. At a constant raw input its approximate steady state is `8192 × raw`. Stock `0x5EEA–0x5EFA` then subtracts right-shifted terms at shifts 15, 19, and 21, adds 34, and stores the low byte. The relevant discharge-range branch corresponds approximately to `59 × raw / 256 - 478` after accounting for that byte wrap.

The port deliberately implements a rounded, saturating estimate:

```text
estimate = clamp(round(raw × 59 / 256) - 478, 0, 100)
```

It rejects raw values below `0x600` and at or above `0xFFF`, then smooths valid samples with a shorter 1/16 IIR. Examples in the implemented formula are raw 2070 → 0%, 2300 → 52%, and 2508 → 100%. These are arithmetic examples, not calibrated voltage/capacity points.

The result must be described as an ADC-derived battery estimate. It is not a voltage measurement, a calibrated fuel gauge, or a complete reproduction of stock battery reporting. Stock uses additional charge-state, initialization, and RGB-load-dependent logic. The port does not infer a voltage-divider ratio, battery capacity, charge polarity, or compensation curve from unavailable circuit evidence. No firmware change to charging hardware or the battery protection circuit is made by these routines.

One-second sampling, 20 ms conversion deadlines, and expiry after three consecutive errors are implementation policy choices. They avoid blocking the keyboard scan when the ADC does not complete. Values remain valid through up to two consecutive failed samples; the third invalidates the estimate until a valid reading recovers it.

## Idle and RGB interaction

The idle policy resets its timer while any key is down or the matrix changes. A held key therefore prevents idle. Unsigned time subtraction handles the normal 32-bit clock wrap. At the configured timeout, the left half suspends lighting and uses a four-millisecond thread wait between scans while retaining UARTs and the clock tree. This is light idle; stock-equivalent deep sleep or battery life is not established.

Global idle should run only on the left, because it observes the merged matrix. Running an independent right-side timer from only right-side keys could blank right lighting while the user continues typing on the left. The right RGB receiver already turns off lighting after 500 ms without a complete left-side frame and receives the left's suspend state in normal RGB packets.

RGB initialization is compatible with this policy. Before initialization the scan hooks are no-ops. The RGB driver retains a suspend state set early, configures its hardware in the off state, and waits for completed nonzero colors before enabling output. On idle exit the first key event remains available to matrix processing; no synthetic reset of the matrix is required. Actual wake latency includes debounce, transport, and scheduler timing and has not been measured.

## Bluetooth review finding

A concrete wake race was reported to the integrating agent: a key could be queued while the cached radio state was still advertising, followed by a later status indicating inactivity. Triggering resume only from new key input would then leave the queued event waiting for another key. The correction belongs in the reliable Bluetooth state machine so it rechecks queued input after receiving fresh inactive status. Also, an input-frame sequence echo while disconnected must not consume unsent HID events. The integrating agent owns those changes and their regression tests; this ADC review does not claim to validate a later Bluetooth revision automatically.

The reviewed design retains key press and release events during reconnect, sends a reliable resume command before releasing them, and distinguishes control commands from queued HID events. Radio power-pin topology and full battery-only wake behavior remain outside these software-only tests.
