# Contributing

Changes and hardware reports are welcome. This project targets the Mistel MD600 Alpha RGB and preserves the original Nordic Bluetooth firmware.

## Report a problem

Use the bug report form. Include the exact model, package version, connected half, menu action, and full error message. State whether the device appears as stock, IAP, or QMK.

Remove personal paths, serial numbers, Bluetooth addresses, pairing data, and account information from logs. Do not upload vendor updater binaries or full firmware dumps.

## Report a working keyboard

Use the hardware report form and the [test checklist](docs/HARDWARE_TESTING.md). Mark untested features as untested. A report of normal operation does not establish interrupted-write recovery.

## Propose a code change

1. Open an issue that describes the problem and expected result.
2. Keep the change focused on that problem.
3. Preserve existing license headers and upstream attribution.
4. Add a regression test for a changed protocol, write boundary, checksum, or failure path.
5. Run the relevant tests and record their actual results in the pull request.
6. Update the guide when the user-visible behavior changes.

For a documentation-only change, read the affected instructions and make sure that their file links resolve. A new firmware build is not required for prose edits.

## Development commands

The [firmware guide](firmware/README_KO.md) lists the pinned QMK and ChibiOS sources and the compiler used for the published images. Use the existing generated overlay or regenerate it from the canonical source. Do not edit both copies independently.

The installer suite uses simulated devices and network responses:

```sh
python3 -m unittest discover -s macos/tests -v
```

Native tests require a C compiler. The sanitizer options require compatible compiler support:

```sh
python3 firmware/tests/run_native_tests.py --sanitize
python3 firmware/tests/run_eeprom_tests.py --sanitize
```

The VIA reader test uses pinned npm dependencies:

```sh
npm ci --prefix firmware/tests/via_reader_check --ignore-scripts
node firmware/tests/validate_via.js
```

Do not record simulated transport results as hardware results. Do not modify saved validation files to claim an unexecuted test passed.

## Firmware and recovery changes

Keep exact model checks, image hashes, write boundaries, and explicit write confirmation. Retain HTTPS certificate validation for recovery downloads. Explain any change to flash layout, storage format, bootloader entry, or Bluetooth transport.

A physical keyboard flash is a separate action from a software test. Do not add automatic flashing to CI or a normal test command. A contributor must explicitly choose to flash their own matching keyboard.

## Licensing

Read [LICENSES.md](LICENSES.md) before copying third-party code. The QMK port and macOS tool have different license notices. Include the source and attribution required by the files you change. Do not add board photographs or vendor firmware without a clear right to redistribute them.
