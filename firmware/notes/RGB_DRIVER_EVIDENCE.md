# MD600 Alpha RGB custom QMK driver

Date: 2026-11-30. This report records implemented behavior and independent software checks. No keyboard was electrically tested. It supersedes the earlier recommendation to hold RGB off in `RGB_POWER_EVIDENCE.md`: matrix and lighting now share one coordinated foreground scan sequence.

## Inputs and reproducibility

The official Archisite Alpha package supplies these application payloads, loaded at address `0x3200`:

| Half | Payload | SHA-256 |
|---|---|---|
| Left | `alpha_MD600_Alpha_L_V1.02.06.payload.dat` | `8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213` |
| Right | `alpha_MD600_Alpha_R_V1.02.00.payload.dat` | `949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717` |

Run from `research/md600-alpha`:

```sh
python3 firmware/notes/generate_rgb_tables.py
python3 firmware/notes/test_rgb_stock.py
```

The generator extracts functional lookup data, not stock program instructions. The driver is independently written C. Mapping metadata is in `rgb_mapping_evidence.json`; test results are in `rgb_stock_test_results.json`.

## Recovered signals

| Role established by stock writes | Left | Right |
|---|---|---|
| Serial data | PB3, AF0 | PC12, AF0 |
| Serial clock | PC15, AF0 | PA14, AF0 |
| Command/latch qualifier | PB5, AF0 | PA15, AF0 |
| Lighting supply/blanking control; HIGH means stock off state | PB4, AF0 | PC11, AF0 |
| Separate grayscale timer output | PD0, AF13 | PC10, AF4 |
| Bank select, shared with keyboard sensing | PA1–PA8 | PA0–PA7 |

The exact external LED driver IC and its datasheet pin names are unknown. The software reproduces the observed stock protocol without assigning an unsupported IC identity.

The timer-output GPIO records are L `0xE051` and R `0xAA2A`. Executing the original GPIO initializer confirmed their active alternate functions and push-pull output configuration. [Holtek HT32F52342/52 datasheet V1.60, Table 3, printed page 25](https://www.holtek.com/webapi/116711/HT32F52342_52_Datasheetv160.pdf) identifies PD0 AF13 as SCTM0 and PC10 AF4 as GPTM1 channel 0. PB4 and PC11 are separate controls; they are not used as timer outputs in this firmware.

All GPIO updates preserve other pins. The code writes the actual AF value directly. Stock's symbolic GPIO function 1 is translated to AF0 on these pins; using AF1 unconditionally would be incorrect. Drive-strength fields use two bits per pin, following the stock GPIO helper.

## Matrix and channel mapping

The stock matrix-to-global-LED table at L `0xE790` has 96 entries, including absent matrix positions. Its populated entries map exactly to 30 left and 34 right LEDs. The driver assigns compact QMK LED indices in electrical matrix order: left 0–29, right 30–63. Both B keys and both spacebars have distinct entries.

Hardware bank maps are at L `0xE2F0` and R `0xACC8`. Each contains 8 banks × 5 positions. Invalid positions contain `0xFF`. For position `j` within a bank, the three stock color components occupy channels `j`, `j+5`, and `j+10`; channel 15 is unused. Unpopulated channels are zeroed. Animation coordinates preserve the stock logical LED raster. They are not measurements of the case geometry.

The 256-entry, 16-bit gamma tables at L `0xE0F0` and R `0xAAC8` are byte-identical. Conversion functions L `0x81D4` and R `0x6730` use these tables. The new converter reproduces all 128 channel words. The serial path emits bits 15 through 6 of each word.

## Serial protocol

Command functions L `0xBE44` and R `0x996C` lower the qualifier, execute two explicit NOPs, raise it, pulse the serial clock the requested number of times, and lower the qualifier. Observed commands are 2 and 18.

Bank functions L `0x834C` and R `0x687C` visit channels 15 through 0. Each channel emits nine clocks with the qualifier LOW and a tenth clock with it HIGH. A startup countdown begins at 255. When its decremented value is 12, 8, 4, or 0, the function sends command 18 and the same short configuration pattern as stock: two zero bits, then eight high-order bits from `0x0C00` with the observed qualifier transitions. The serial data line ends HIGH.

The independent test compares every GPIO write in the C implementation with execution of the original Thumb routines, including repeated writes of the same level. It verifies event order and values, not nanosecond timing. Compiler instruction selection, interrupts, and bus timing can change pulse duration.

## Timers and coordinated refresh

| Property | Left | Right |
|---|---|---|
| Grayscale timer base | `0x40034000`, SCTM0 | `0x4006F000`, GPTM1 |
| Clock gate at `0x40088030` | bit 28 | bit 9 |
| Stock timer record | `0xE318` | `0xACF0` |

Executing L `0x84AC` / R `0x6988` with the stock records and flags `0x0B` produced the same setup: timer control `+0x10=0`, channel 0 mode `+0x40=7`, polarity `+0x74=0`, channel control `+0x50=1`, reload `+0x88=2`, prescaler `+0x84=0`, counter `+0x80=0`. The caller separately writes compare `+0x90=1`. The port reproduces these values under its recovered 48 MHz system clock.

Before a keyboard scan, the driver clears all bank lines, stops and resets the grayscale counter, waits 10 microseconds, sends command 2, and raises the qualifier. The matrix scanner then uses the same GPIOA pins. After the scan, the driver raises one bank line, starts the grayscale timer, advances the bank index, and preloads the following bank. This is the ordering in stock interrupt handlers L `0x346C` and R `0x3384`.

There is no independent RGB ISR that can change matrix sense pins during a scan. Unlike stock's BFTM-scheduled loop, this implementation advances one bank per QMK foreground scan. Its actual refresh frequency and duty cycle depend on QMK workload. Brightness uniformity, flicker, and usable maximum scan load require hardware measurement.

## QMK, VIA, transport, and idle

The left QMK RGB Matrix engine owns effect, color, brightness, and enable state. The custom driver receives completed QMK frames. The right half ignores its own QMK renderer and uses complete frames received from the left.

Remote RGB is a versioned custom inter-half protocol. Each full right frame uses two 57-byte bodies, each carrying 17 RGB LEDs. The existing Alpha frame layer provides CRC protection. Part 1 must match part 0's sequence and enable state. The receiver changes its active channel data only after both parts arrive. A rendering update cannot alter an in-flight snapshot. The sender limits complete frames to 50 per second and repeats unchanged frames every 200 ms. The right half goes dark after 500 ms without a complete frame. This protocol requires matching custom firmware on both halves; the stock right firmware does not understand it.

`alpha_rgb_set_suspended(true)` immediately stops the local timer, clears banks, raises the stock off control, and disables the serial output directions. The next remote snapshot carries the disabled state. Resuming restores the latest color frame. Black frames also turn off the corresponding half. The right-side timeout and matching-frame check prevent a disconnected half from retaining stale lighting indefinitely.

RGB initialization is deferred to QMK's driver initialization. Scan hooks are no-ops until initialization. A suspended state set before initialization is retained. Initial zero framebuffers leave lighting off until a completed frame provides visible channels. The timer can run only after the matrix scanner has returned its sense pins to low outputs.

## Power signals and limits

L `0x6910–0x6958` calculates weighted RGB sums for the two 48-position stock color rasters and stores them at `0x200017BC` and `0x200017C0`. They are sums, not bitmaps. The PA15 control task at L `0x61F8` tests these sums; a nonzero right sum participates in periodic PA15 assertion/release. L `0x81D4` also calculates a separate gamma-weighted sum at `0x200003F0`.

The physical destination and required load-related behavior of PA15 are not established. This driver does not fabricate a new PA15 timing policy. Consequently stock-equivalent power management and RGB load compensation are not claimed. Cell calibration, current draw, battery-only RGB startup, long-term thermal behavior, actual color order, and deep sleep remain hardware validation items.

## Completed software checks

| Check | Cases | Result |
|---|---:|---|
| All channel words versus actual stock converter | 58 | Passed |
| Every per-bank serial GPIO write, including startup configurations | 14 | Passed |
| Command GPIO writes | 6 | Passed |
| Stock grayscale timer initialization | 2 | Passed |
| Immutable remote frames, ordered atomic commit, malformed packet rejection, rate limit, heartbeat, and disable | Bounded scenarios | Passed |
| Remote sequence wrapping | 260 frames | Passed |

These tests establish software agreement with the available stock evidence. They do not establish PCB continuity or operation on the user's keyboard.
