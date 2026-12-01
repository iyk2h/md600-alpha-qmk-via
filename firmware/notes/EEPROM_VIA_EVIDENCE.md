# VIA and persistent settings evidence

This is an implemented experimental port, not a claim of a hardware-tested
release. There has been no device flashing, physical power interruption, or
USB/VIA round-trip test in this workspace.

## Storage choice

The official left application begins at `0x3200`, contains 48,712 bytes and
ends at `0xF048` (exclusive). Its SHA-256 is
`8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213`.
The new linker explicitly reserves `0xDC00..0xEFFF`, which falls entirely
inside that old application. This is a deliberate reassignment of application
space. It is **not** a claim that an undocumented factory sector is free.
The complete left binary, including initialized RAM data, must end before
`0xDC00`. The IAP/version area below `0x3200`, the IAP header at `0x3BF8`,
and option-byte addresses are outside the journal write allowlist.

The stock left code does communicate with external SPI NOR: `0xCC24` uses
JEDEC command `0x9F` and compares two ID bytes with `C8 40`; `0x9738` reads
using command `0x03`; `0x96B8` uses program command `0x02`; `0x97A4` uses
4-KiB erase command `0x20`. This does not establish an exact part capacity
or prove a free sector. This port therefore does not use that device for VIA.

## Journal format

Two 2,560-byte banks start at `0xDC00` and `0xE600`. A bank contains a 32-byte
header and a 2,048-byte logical EEPROM image. The header has a format magic,
schema, generation, length, CRC-32, inverted CRC, format salt and commit word.
CRC-32 covers the first 16 header bytes and the complete logical image.

On commit, only the inactive bank is erased. Each 32-bit word is programmed
at most once between erases, and erased `FFFFFFFF` payload words are skipped.
The complete candidate is read back and checked before the commit word is
programmed. The previous valid bank is retained. Startup chooses the newest
complete, CRC-valid bank using an unsigned wrap-safe generation comparison.
An interruption can discard uncommitted edits; it does not require destroying
the preceding complete snapshot. This is a two-bank snapshot design, not a
claim of unlimited endurance or distributed wear leveling.

QMK updates the RAM image immediately. The foreground task flushes after
1,000ms without changes. Explicit maintenance reboot calls `alpha_eeprom_flush`.
No-op writes cause no flash writes. A failed geometry/program/verify check
latches a visible error and disables automatic retries. Status `0x05` means
ready + valid saved image, with no dirty or error bit. VIA's ordinary write
acknowledgement alone is not proof that a deferred flash commit succeeded.

## HT32 flash programming evidence

Holtek's HT32F52342/52 manual v1.40 defines FMC at `0x40080000`, 512-byte
pages, word-program command `0x04`, and page-erase command `0x08`. The
OPM field occupies OPCR **bits[4:1]**: idle field `0x6` is register `0x0C`,
commit `0xA` is `0x14`, finished `0xE` is `0x1C`. Procedural text that calls
the field “OPM[3:0]” must not be mistaken for the register bit position.

This implementation requires runtime `PSSR=512`, `PNSR=255`, Holtek
manufacturer field `0376`, unprotected journal pages, and enabled/ready HSI.
The exact board silicon marking has not been physically read; unexpected
geometry causes refusal, not an address fallback. PPSR bits protect page
pairs in this accepted geometry. The driver never writes option bytes or
uses mass erase. The command loop is in `.ramtext`; startup must copy it to
SRAM. IRQs are masked for each individual erase/program operation, and data
is read back with prefetch disabled. Actual timing and concurrent Bluetooth
UART behavior still need a board test.

Primary references:

- Holtek manual (FMC chapter, especially pp48, 52, 56, 58, 60, 64–66):
  <https://www.holtek.com/webapi/187541/HT32F52342_52_UserManual_v140.pdf>
- Official Chinese edition corroborating OPCR field location:
  <https://www.holtek.com.cn/webapi/187536/simHT32F52342_52_UserManual_v140.pdf>
- Holtek datasheet:
  <https://www.holtek.com/webapi/116711/HT32F52342_52_Datasheetv160.pdf>
- Official stock archive:
  <https://archisite.co.jp/wp-content/uploads/2024/02/MD600-Alpha-RGB-BT-FW-20240126.zip>

The manual download endpoints returned HTML during this session, so no fake
PDF copy is bundled. Indexed primary-document extracts and the matching
ChibiOS register definitions were compared. Code behavior is still subject
to verification on the user's actual silicon.

## VIA definition and verification

The custom V3 JSON maps all 64 physical positions in `matrix_evidence.json`,
including both B, Space and Fn keys. The physical rendering is a flat diagram;
angles and keycap dimensions are not a measured mechanical model.
The official `@the-via/reader` package, pinned to 1.14.3, validates and converts
the definition. The same validator explicitly rejects vendor ID `0xFEED`.
This port therefore uses local prototype IDs **4D41:A600** (left) and
**4D41:A601** (right). These are not claimed to be registered or official
Mistel USB identifiers. The original IAP identifiers remain separate.

The seven custom labels match `QK_KB_0` onward in this exact order:
BT1, BT2, BT3, Pair-hold, USB, Bluetooth, Auto. The explicit RGB Matrix
keycode module selects protocol-13 `RM_*` keycodes. A custom menu uses the
standard QMK RGB Matrix channel 3, value IDs 1 through 4. Its effect list is
Off=0, Solid=1, Breathing=2, Cycle All=3, Cycle Left/Right=4, matching the
conditional effect enum in this exact build. The general VIA built-in menu
assumes all effects and would show incorrect names for this smaller build.

The pinned QMK reports VIA protocol 13 and keycode dictionary version 0.0.9.
`QK_KB_0` is `0x7E00`, so the seven custom codes occupy `0x7E00..0x7E06`.
Four 12x8 layers consume 768 bytes. QMK's packed core settings consume 37
bytes, VIA metadata 4 bytes, leaving 1,239 shared bytes for 8 macros.

This fork's `find_info_json()` returns child files before parent files and
`merge_info_jsons()` applies them in that order. A parent `eeprom.driver`,
`usb.pid`, or `keyboard_name` would therefore overwrite its side's setting.
Those three properties belong only in each side's `keyboard.json` here.
The common file supplies the prototype VID. `verify_usb_elf.py` reads the
actual linked DeviceDescriptor, ProductString and RawReport bytes to catch
stale or incorrectly inherited IDs, names and raw-HID report sizes.

Reproduce the portable journal checks:

```sh
python3 firmware/tests/run_eeprom_tests.py --sanitize
```

This exercises 3,681 simulated interruptions before, during and after flash
operations, corrupted records, generation wrap, bounds and no-op writes. The
simulator forbids every repeated program to a word until page erase.

Reproduce official VIA validation (Node/npm required):

```sh
npm ci --prefix firmware/tests/via_reader_check --ignore-scripts
node firmware/tests/validate_via.js
```

The package emits upstream schema initialization warnings. The validation
report records them; they do not represent rejected Alpha definitions.
Results are in `eeprom_validation.json` and `via_validation.json`.
