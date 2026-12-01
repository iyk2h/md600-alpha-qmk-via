# Changelog

Installer/package versions and firmware versions are listed separately.

## 0.2.1 · 2026-12-01

Installer 0.2.1 includes QMK firmware 0.2.0.

- Use the macOS system curl client for official recovery downloads.
- Retain HTTPS certificate validation, HTTPS-only redirects, size limits, and pinned SHA-256 values.
- Report certificate and timeout failures before USB access.
- Add ten download regression tests, for 29 installer/download tests in total.
- Document Python certificate setup and direct import of the official ZIP.
- Record one user report of successful operation on an MD600 Alpha RGB.
- Add English onboarding, contribution instructions, and structured hardware and bug reports for public distribution.

The firmware bytes match 0.2.0. The user report did not include feature-level results or recovery tests.

## 0.2.0 · 2026-11-30

- Build separate QMK images for the left and right halves.
- Add a four-layer VIA definition and persistent keymap storage.
- Implement communication with the original Nordic Bluetooth module.
- Add RGB effects, battery estimates, and idle behavior.
- Add the macOS installation, metadata backup, and stock recovery tool.
- Include source, build information, protocol evidence, Korean guides, and software validation records.

The original automated validation used Linux and simulated device transports. It did not flash a physical keyboard.
