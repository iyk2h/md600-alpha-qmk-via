# Changelog

Installer/package versions and firmware versions are listed separately.

## Unreleased

- Treat a short HID write on a stock or IAP reset request as a lost reply, not as a failure. The half can reboot before macOS completes the report.
- Confirm each reset by USB enumeration. Continue only when the selected side shows exactly one interface, in the expected mode. Bootloader entry waits for IAP mode. Application start waits for the stock or QMK application.
- Make menu `8` wait for the application, compare the USB serial, and show the device that appears.
- Keep the immediate stop for a short write on all other commands, including the version probe before the erase.
- Add eight regression tests for these paths.
- Add the official left stock V1.02.04 as a menu `6` choice. The default left image stays V1.02.06.
- Download the 2023-09 Archisite ZIP for V1.02.04 with the same HTTPS client and pinned size and SHA-256 checks as the default ZIP.
- Add `prepare_stock.py --left-v1.02.04` and `alpha_installer.py install --stock-version V1.02.04` for the CLI.
- Record a detailed hardware follow-up. On one keyboard, DIP 1 (Mac layout) did not swap the left Windows and Alt keys on left V1.02.06. The swap worked again after a write of the original V1.02.04.
- Add seven regression tests for the version choice, the second archive, and its cache.

## 0.2.1 · 2026-12-01

Installer 0.2.1 includes QMK firmware 0.2.0.

- Use the macOS system curl client for official recovery downloads.
- Retain HTTPS certificate validation, HTTPS-only redirects, size limits, and pinned SHA-256 values.
- Report certificate and timeout failures before USB access.
- Add ten download regression tests, for 29 installer/download tests in total.
- Document Python certificate setup and direct import of the official ZIP.
- Record one user report of successful operation on an MD600 Alpha RGB.
- Correct the hardware report on the same date: stock restoration required a separate procedure, and the DIP switches did not work.
- Clarify that the report does not establish successful recovery through menu `6` or identify the separate recovery procedure.
- Separate the reported DIP symptom from the existing QMK implementation limit.
- Add English onboarding, contribution instructions, and structured hardware and bug reports for public distribution.

The firmware bytes match 0.2.0. This documentation correction does not change the binary versions. The separate recovery steps, menu `6` result, and firmware state during the transition were not supplied. No complete feature checklist was supplied.

## 0.2.0 · 2026-11-30

- Build separate QMK images for the left and right halves.
- Add a four-layer VIA definition and persistent keymap storage.
- Implement communication with the original Nordic Bluetooth module.
- Add RGB effects, battery estimates, and idle behavior.
- Add the macOS installation, metadata backup, and stock recovery tool.
- Include source, build information, protocol evidence, Korean guides, and software validation records.

The original automated validation used Linux and simulated device transports. It did not flash a physical keyboard.
