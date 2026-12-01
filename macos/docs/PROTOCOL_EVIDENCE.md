# Protocol evidence and limits

The initial implementation and automated tests used Linux without access to a physical keyboard. On 2026-12-01, a user reported successful operation on an MD600 Alpha RGB. The report did not include device logs, operating system details, or a feature checklist. See the [hardware report](https://github.com/yangbooom/md600-alpha-qmk-via/blob/main/docs/HARDWARE_TESTING.md).

The installer implements the observed CYKB/Alpha protocol with model, partition, and checksum guards. The user report does not establish interrupted-write recovery or compatibility with every PCB revision.

## Direct evidence from the official Alpha package

Official source: [Archisite MD600 Alpha RGB BT FW 20240126](https://archisite.co.jp/wp-content/uploads/2024/02/MD600-Alpha-RGB-BT-FW-20240126.zip). ZIP SHA-256: `1915f5432319bdf461ee17a18dc6eeebf1011f2c381c7ca72fa6a8f2e39eec4c`.

The local analysis decoded the official updater containers as data. No vendor executable was run. The extraction algorithm was checked by comparing the complete resulting payload hashes, vector tables, descriptors and application headers.

| Property | Left | Right |
|---|---|---|
| Stock app VID:PID | `04D9:0511` | `04D9:0512` |
| IAP VID:PID in updater metadata | `04D9:1511` | `04D9:1512` |
| App signature at `0x3BF8` | `04045200` | `04046080` |
| Following header words | `34000001 00020004` | `34000001 00020004` |
| App base | `0x3200` | `0x3200` |
| Official app bytes | 48,712 | 35,980 |
| Official app SHA-256 | `8bd1b6693ac239c824c81d1be314bbf94c954ed71cba6800a5066f0091521213` | `949fb3f3a9d17555eb7ea22c81dbc438b196df77b6753dd090a15209d10e3717` |

The Alpha left stock HID command handler at `0xC39C` accepts reset command `0x11`, exposes the information block at `0x400` through `0x12/0`, the header word at `0x3C00` through `0x12/1`, mode through `0x12/2`, and eight 60-byte version slices through `0x12/0x20..0x27`. The reset helper at `0x811C` uses the same SRAM IAP magic `0x55AAFAF5`. This supports read-only stock discovery, version backup and the stock-to-IAP entry request.

The stock HID collection descriptor has vendor usage page `0xFF00`, top-level usage `1`, input usage `2`, output usage `3`, and 64-byte reports. The client accepts usage `1` or `2` with exact Alpha IDs and then checks the returned IAP identity. Its QMK endpoint uses usage page `0xFF60`, usage `0x61`, 32-byte reports. QMK uses local prototype VID `0x4D41` and PIDs `A600/A601`; these are separate from the original IAP identities.

The separate updater for Nordic has PID `1513` and signature `211C3000`. The installer has no matching profile, no Nordic protocol and no Nordic image extraction.

## Shared CYKB protocol, with Alpha-specific runtime checks

Primary implementation reference: [pok3r-custom/pok3rtool, cykb.py](https://github.com/pok3r-custom/pok3rtool/blob/7da3d5169bd5d7218464d302024e97c0d109999a/pok3rtool/cykb.py), commit `7da3d5169bd5d7218464d302024e97c0d109999a`.

Primary reverse-engineering reference: [jpsutton/mk-typist-research, stock-iap.md](https://github.com/jpsutton/mk-typist-research/blob/4b2ca5f1355ab68b738b407196ea2f7c63df06b0/docs/stock-iap.md), commit `4b2ca5f1355ab68b738b407196ea2f7c63df06b0`. The Typist author read and tested a different CYKB bootloader. Its bootloader disassembly is evidence for the shared protocol, **not a direct dump or physical test of Alpha IAP**.

The implementation uses 64-byte requests/replies, four-byte command headers, erase `1D/00`, sum `1D/01`, CRC `1D/02`, set/get address `1E/01` and `1E/00`, and write `1F/len` with `1E/02` next-address acknowledgments. Offsets are relative to the version page at `0x3000`. Each application packet contains at most 52 bytes and uses the public 52-byte repeating stream recovered by pok3rtool. Version metadata is unencoded. Both verification values are computed over the encoded app.

Before any erase, the client requires the selected Alpha IAP VID/PID and signature, 512-byte page size and application offset, sufficient reported size, IAP mode, matching firmware header, valid stack/reset vectors, allowed length, a completed version backup or verified recovery template, and matching device information after re-enumeration. Unknown replies, geometry or identities stop the operation.

These checks prevent an assumed protocol from silently being applied to a different model. They do not replace an Alpha bench test. In particular, Alpha's IAP erase/write implementation itself was not dumped in this project. App readback becomes available only after this QMK has started, through the bounded maintenance endpoint supplied here.

## Version template and commit

The Alpha official update carries a 180-byte version template. Its byte at `0xAE` is moved to `0xB2`, and `0xAE` is set to `FF`, to construct live boot magic `001C5AA5`. This rule is documented from vendor templates and observed live pages by the Typist author. Alpha templates match the reviewed structure exactly. The client validates the result's magic, required words and Alpha app VID/PID.

The version page is erased first. After app checksums pass, metadata is written, then the four-byte boot magic at relative offset `0xB0` is written last. A host or link interruption before the commit does not deliberately authorize booting a partially written app. No destructive command is automatically retried after an ambiguous response.

Version reads are proved in the stock app, but not directly established for Alpha IAP. The client probes this read-only capability before erase and requires a fresh mode reply afterwards. If supported, it verifies the committed prefix (up to 480 bytes) before app start. A mismatch stops without reset. If unsupported, it records write-address acknowledgments only and requires the post-boot app's version read before marking the menu operation complete. A no-reboot CLI operation in that branch remains `complete: false`. Stock restoration reads metadata through the original stock application after reboot; it never claims full stock application readback.

The IAP information block identifies a model/profile, not a proved unique physical unit. Nonempty USB serials are compared when available in both modes. Without them, the workflow relies on one directly connected half plus matching profile information, not a unit-unique attestation.

## Write limits

- Absolute writes and erases stay within `0x3000..0xFFFF`. IAP code below `0x3000` is never addressed by write/erase operations.
- QMK app writes start at `0x3200`. Left QMK ends at or below `0xDC00`; the `0xDC00..0xEFFF` VIA journal is preserved during a QMK update.
- Official left restoration ends at `0xF048`, so its erase/write span covers the VIA journal. The interface discloses that settings will reset.
- The maintenance endpoint reads only the version page, app region, and 52-byte public IAP information block. It has no flash write/erase command. Reboot requires a fixed explicit request key and flushes pending left EEPROM writes first.

## macOS distribution and dependency evidence

The `.app` is a shell launcher for Terminal with source, release images and offline dependencies. It is not a compiled universal Mach-O application and does not embed Python. It is unsigned and not notarized. Both CPU architectures are supported through the matching interpreter and official [hidapi 0.15.0 wheels](https://pypi.org/project/hidapi/0.15.0/), whose names, URLs and SHA-256 hashes are recorded in `wheels/manifest.json`.

The app minimum is macOS 10.15 on Intel. Apple Silicon wheels require 11.0. Older Python-specific wheel tags are recorded individually; these tags are dependency metadata, not proof of a successful runtime test. The recommended interpreter is ordinary CPython 3.14 from [Python.org](https://www.python.org/downloads/macos/).

Apple's documented per-app approval path is [Safely open apps on your Mac](https://support.apple.com/102445). No script changes Gatekeeper settings or removes quarantine attributes.

## Automated verification

`python3 macos/tests/run_tests.py` runs 29 simulated tests and writes `macos/validation.json`. Nineteen transport tests cover wrong half, invalid header/vectors/hash, Nordic exclusion, partition bounds, normal write/verify/last commit, erase and write timeouts without retry, bad next-address response, bad device CRC, corrupt commit readback, unsupported IAP version reads, application readback mismatch, backup hash/side mismatch, serial comparison, and invalid battery diagnostics. The official extraction was also exercised on the exact downloaded ZIP, and the results matched the independent static-analysis payload hashes.

Ten download tests cover the macOS system-curl path, certificate failure, timeout, size and hash rejection, and local archive/cache handling. They use simulated network responses. A separate Linux run downloaded the official ZIP and extracted both applications after all pinned hashes passed.

These automated results establish code and artifact consistency. They do not establish Mac USB permission behavior, transport timing, or electrical and wireless performance. The separate user report records successful device operation without extending those automated results.
