# Build and verification

The macOS installer package is **0.2.1**. The included QMK images are **0.2.0**.
Packaging does not compile or flash firmware. All commands below run from the
repository root and do not open a keyboard.

## Check the source and included images

Use Python 3.9–3.14 and a C11 compiler named `cc`. The CI configuration uses
Python 3.12 on Linux. These tests do not require the macOS HID wheels.

```sh
python3 macos/tests/run_tests.py
python3 firmware/verify_artifacts.py
python3 firmware/tests/run_native_tests.py --sanitize
python3 firmware/tests/run_eeprom_tests.py --sanitize
```

The installer tests simulate HID and download responses. Native tests check the
Bluetooth protocol, adapter, split link and power policy. EEPROM tests simulate
interruptions in a NOR flash model. None of these tests measures physical flash
timing, wireless performance, or recovery after a real power interruption.

To validate the VIA JSON with the pinned official reader, install Node.js and npm:

```sh
npm ci --prefix firmware/tests/via_reader_check --ignore-scripts
node firmware/tests/validate_via.js
```

The reader's upstream schema warnings are recorded separately from failures in
this keyboard definition.

## Assemble the macOS download

```sh
python3 package_release.py
```

This creates:

- `dist/md600_alpha_via_macos-v0.2.1.zip`
- `dist/md600_alpha_via_macos-v0.2.1.zip.sha256`
- `dist/release-validation.json`

The ZIP includes the Terminal launcher app, Python installer source, pinned HID
wheels and licenses, the two QMK images, VIA definition, and documentation. It
contains an internal `SHA256SUMS.txt`. The packager checks image and wheel hashes,
app/source consistency, executable permissions, local guide links, and the final
ZIP. It does not need the original development workspace, a QMK checkout, a Mac,
network access, or vendor firmware downloads.

The app itself can also be assembled with:

```sh
python3 macos/build_app.py
```

This produces `macos/MD600_Alpha_Installer.app`. The build does not embed Python,
sign or notarize the app, or test macOS execution. Python must be installed on the
target Mac. Generated app bundles and `dist/` are ignored by Git.

## Rebuild QMK firmware

Install Git, GNU Make, Python dependencies for QMK, and Arm GNU Toolchain
**14.3.Rel1 / GCC 14.3.1**. The original build used QMK CLI **1.2.0**. Put
`arm-none-eabi-gcc` and `qmk` on `PATH`. A different toolchain may produce different
bytes; use the resulting manifest rather than assuming the published image hash.

```sh
git clone https://github.com/jpsutton/qmk_firmware.git qmk_reference
git -C qmk_reference checkout 8ce2bbd33b9399e1beeb46a03ad27d022ce2416e
git -C qmk_reference submodule update --init lib/chibios lib/chibios-contrib
python3 firmware/build.py qmk_reference
python3 firmware/verify_artifacts.py
```

The script checks the QMK revision and both ChibiOS revisions before copying the
overlay. It rejects an existing keyboard port if its files differ. Use a separate
clean checkout when changing the port. Both halves must be built and installed
as a matching pair.

| Dependency | Required commit |
|---|---|
| QMK fork | `8ce2bbd33b9399e1beeb46a03ad27d022ce2416e` |
| ChibiOS | `6170ddf92d55be54c89b708d1882eea229edeb2c` |
| ChibiOS-Contrib | `5a9ad82b6ba4f649cdb800e8c2bbc9be2d3ce767` |

Outputs in `firmware/experimental_binaries/` include BIN, Intel HEX, ELF, and a
manifest with vector/header checks and SHA-256 hashes. `firmware/build.py` does not
send a flash command. Flashing uses the separate Alpha installer workflow.

## Edit the canonical source

The source inputs are `firmware/common/`, `firmware/keymap.c`,
`firmware/linker/HT32_MD600_ALPHA.ld`, `firmware/make_overlay.py`, and the recovered
matrix description in `matrix/matrix_evidence.json`. Regenerate the QMK overlay:

```sh
python3 firmware/make_overlay.py
```

This works without `qmk_reference/`: the reviewed linker script is included with
its original Apache-2.0 notice. Regeneration does not alter the included firmware
images. Rebuild both images after a functional source change. Avoid editing both
the generated overlay and the canonical inputs independently.

With the Arm tools available, inspect a rebuilt ELF:

```sh
python3 firmware/tests/verify_usb_elf.py --left-elf firmware/experimental_binaries/md600_alpha_left_EXPERIMENTAL.elf --right-elf firmware/experimental_binaries/md600_alpha_right_EXPERIMENTAL.elf
python3 firmware/tests/verify_eeprom_elf.py firmware/experimental_binaries/md600_alpha_left_EXPERIMENTAL.elf
```

## Optional reverse-engineering checks

Stock-code emulation scripts under `firmware/notes/`, `matrix/`, and `bluetooth/`
need the exact vendor inputs and additional Unicorn/Capstone dependencies. They
are research tools, not prerequisites for installing or packaging this release.
Vendor binaries, large vendor disassemblies, photos, and signed CDN URLs are not
distributed here. Use each script's documented input hashes and the official
recovery ZIP. The normal CI checks do not download or execute vendor programs.

For reported real-device results and remaining unverified cases, see
[hardware testing](HARDWARE_TESTING.md). The historical build/test JSON files
describe their original runs; a source check is not a hardware certification.
