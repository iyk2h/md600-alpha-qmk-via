# MD600 Alpha RGB: QMK + VIA

[한국어](README_KO.md) · [Downloads](https://github.com/yangbooom/md600-alpha-qmk-via/releases) · [Hardware reports](docs/HARDWARE_TESTING.md)

QMK firmware and VIA support for the Mistel MD600 Alpha RGB, with a macOS installer and stock recovery tool. The firmware keeps the original Nordic Bluetooth module and communicates with its existing firmware.

| Component | Version |
|---|---|
| Installer and package | 0.2.1 |
| QMK firmware | 0.2.0 |
| VIA definition | V3, four layers |

## Device and test status

This project targets the MD600 Alpha RGB. Do not use these images on a plain MD600, MD600 V3, MD770, or another keyboard.

On 2026-12-01, a user reported successful operation on an actual MD600 Alpha RGB. The user later reported two limits: stock restoration required a separate procedure, and the DIP switches did not work. A detailed follow-up identifies the cause of the DIP symptom: left stock V1.02.06 did not do the DIP 1 swap, and the original V1.02.04 did. See [hardware testing](docs/HARDWARE_TESTING.md) for the exact scope.

The project also includes ARM build results, software simulations, and 29 installer/download tests. These are separate from the device report. Interrupted-write recovery, battery calibration, and compatibility with other PCB revisions still need specific evidence.

This is an unofficial, experimental port. It is not a Mistel release or an officially registered VIA keyboard.

## Before you install

| Item | Current status |
|---|---|
| Stock DIP switches | Their functions are not implemented in QMK. On stock firmware, switch 1 (Mac layout) did not work with left V1.02.06 and worked with left V1.02.04. |
| Stock recovery | Menu `6` wrote both halves and passed the IAP checks. The left half stopped at application start, so the check after boot was manual. The separate procedure was a left V1.02.04 write, which menu `6` now offers. |

These results come from one keyboard. Read [the recovery limits](#recover-after-an-error) before installing.

## Features and limits

| Feature | Implementation |
|---|---|
| Keys and split link | 64 keys, left controller, separate images for both halves |
| VIA | Four layers, eight macros, persistent keymap storage |
| Bluetooth | Original Nordic firmware, three slots, explicit pairing and output selection |
| RGB | Solid color, Breathing, Cycle All, Cycle Left Right |
| Idle mode | Lights off after three minutes, reduced scan frequency |
| macOS tool | Device information, metadata backup, installation, readback, stock recovery |

VIA configuration requires USB. The saved keymap also applies to Bluetooth input. Stock DIP-switch functions and stock onboard macro programming are not implemented. The key report supports six simultaneous keys plus modifiers. Battery percentage is an estimate, and stock deep-sleep battery life is not established.

## Install on macOS

Use the installation ZIP from [Releases](https://github.com/yangbooom/md600-alpha-qmk-via/releases). For a source checkout, run `bash macos/Launch.command` from the repository root. To generate the `.app` instead, run `python3 macos/build_app.py` from the same directory. This also sets the launcher permissions. The installation ZIP already includes the `.app`.

Use ordinary CPython 3.9–3.14. The minimum macOS version is 10.15 on Intel or 11 on Apple Silicon. The recommended interpreter is ordinary [Python 3.14 universal2](https://www.python.org/downloads/macos/). Bundled HID libraries do not support Python 3.15 or free-threaded Python.

The app opens a Korean Terminal menu. Keep another keyboard available, close VIA, and connect only one half directly to the Mac. Disconnect the cable between halves during installation.

1. From the installation ZIP, open `macos/MD600_Alpha_Installer.app` or `macos/Launch.command`. From source, run `bash macos/Launch.command` in the repository root.
2. Select `1` to list devices, then `2` for device information. Enter `R` or `L` for the connected half.
3. Select `3` to download and prepare the official stock recovery files.
4. Select `4` to save the available backup information. A stock backup is not a complete firmware dump.
5. Select `5` to install QMK. Read the target, image hash, and confirmation phrase before you continue.
6. Install the right half first, then connect the left half alone and repeat the procedure.
7. After both installations finish, reconnect the halves and connect the left half to the Mac by USB.

The installer leaves the original IAP bootloader and Nordic firmware outside its write range. IAP is the original firmware update program. The app is unsigned and not notarized. Follow [Apple's per-app opening instructions](https://support.apple.com/102445) if macOS blocks it.

The full Korean instructions are in [the macOS guide](macos/docs/MACOS_GUIDE_KO.md). `START_HERE.html` is an offline overview.

### Certificate error in menu 3

Installer 0.2.1 uses `/usr/bin/curl` on macOS with HTTPS certificate validation and fixed file hashes. This avoids the download's dependency on Python's certificate setup. Menu 3 does not open the keyboard or write its firmware.

If an older app reports `CERTIFICATE_VERIFY_FAILED`, exit with `0` and open the new package. Make sure that the menu banner says `0.2.1`, then select `3` again. The guide also explains Python's `Install Certificates.command` and how to import the exact official ZIP with `--archive`.

## Configure VIA

1. Close the installer and open [VIA](https://usevia.app/) in Chrome or Edge.
2. Enable Show Design tab in Settings.
3. In Design, turn off the V2 definition option and import `firmware/via/md600_alpha_rgb_v3.json`.
4. In Configure, select Authorize device and choose the left device, `4D41:A600`.
5. Change a key and wait at least two seconds for storage to finish.
6. Close VIA and use installer menu `2`. Successful storage reports `eeprom_flags=5` and `eeprom_error_code=0`.

Leave `MO(1)` on at least one Fn key. The USB IDs are local prototype values, not registered manufacturer IDs.

| Key combination | Action |
|---|---|
| Fn + Q / W / E | Bluetooth slot 1 / 2 / 3 |
| Hold Fn + P for two seconds | Pair the current slot and replace its existing bond |
| Fn + U / B / A | USB / Bluetooth / automatic output |
| Fn + T / R | Toggle RGB / next effect |
| Fn + V / C | Increase / decrease brightness |

See [the firmware guide](firmware/README_KO.md) for the full keymap and build instructions.

## Recover after an error

On one keyboard, menu `6` wrote both halves and passed the IAP checks. The left half then needed V1.02.04 for DIP 1. The menu paths that follow describe the implemented recovery steps.

If writing is still in progress, keep the cable connected. After an error stops the operation, save its message and the `install-*.json` log. Do not select menu `8` after an interrupted write. It starts the current application without repairing it.

| Device state | Recovery path |
|---|---|
| Left IAP `04D9:1511` or right IAP `04D9:1512` | Select menu `6` and the matching half to attempt stock recovery. |
| QMK `4D41:A600` or `4D41:A601` | Menu `6` attempts IAP entry first. QMK visibility alone does not prove that entry will succeed. |
| Left `maintenance_error=5` | The failed settings flush blocks IAP restart. Save menu `2` output before further action. |
| No app or IAP accessible by USB | This package does not provide a proven software-only recovery path. |

Recovery uses stock right V1.02.00 and left V1.02.06 by default. For the left half, menu `6` also offers V1.02.04 from the official 2023-09 ZIP. On one keyboard, DIP 1 (Mac layout) worked only on V1.02.04. This choice is in the source after release 0.2.1. The 0.2.1 release ZIP does not have it. These versions can differ from your original installation. Left stock recovery erases VIA settings. Keep both halves on the same firmware family.

Backups and logs are under `~/Library/Application Support/MD600 Alpha/backups/`. Recovery files are under `~/Library/Application Support/MD600 Alpha/stock-recovery/`.

## Source, tests, and contributions

The [firmware guide](firmware/README_KO.md) lists pinned upstream commits, compiler versions, and build commands. [Validation records](VALIDATION_KO.md) describe each test and its limits. The [protocol notes](macos/docs/PROTOCOL_EVIDENCE.md) link the original research and firmware sources.

Run the installer tests without a connected keyboard:

```sh
python3 -m unittest discover -s macos/tests -v
```

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Use the issue templates for bugs and hardware reports. Do not publish private device information or full firmware dumps in an issue.

## Licenses

QMK port files use GPL-2.0-or-later unless a file specifies another license. The macOS tool uses GPL-3.0-or-later. Existing startup, ChibiOS, and HID library notices remain in place. See [LICENSES.md](LICENSES.md) and [third-party notices](macos/licenses/THIRD_PARTY_NOTICES.md).

The repository does not redistribute the original vendor firmware, Nordic SoftDevice, or board photographs. The recovery tool obtains the official archive on your machine and validates its pinned hashes.
