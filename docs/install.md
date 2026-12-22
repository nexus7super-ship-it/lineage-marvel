# Installation

> [!CAUTION]
> This erases all data on the phone and is done at your own risk. The package also writes firmware
> to the inactive slot. Read the whole page first and stop if a step fails.

## Requirements

- Model **XT2605-1**. Check it in Settings > About phone. XT2605-2 and XT2605-4 use identical stock firmware and may
  work, but are untested. Never use XT2605-3, it is a different device. See [other models](device.md#other-models).
- The stock firmware **A171WEH.36-31**, exactly this version. Check the build number with
  `adb shell getprop ro.build.id`. Never install this ROM over a newer stock firmware: the package
  contains the 36-31 firmware images and would downgrade the phone, which can brick it
  because of the rollback protection.
- Current `adb` and `fastboot` on the computer.
- A battery level above 50 %.
- `lineage-24.0-*-UNOFFICIAL-marvel.zip` and `recovery.img`, both from `out/target/product/marvel/` of your build.

Boot stock at least once and check that calls, SMS and mobile data work. Remove your Google accounts from the phone.

## 1. Unlock the bootloader

1. Enable the developer options and turn on "OEM unlocking".
2. Follow [Motorola's instructions](https://motorola-global-portal.custhelp.com/app/standalone/bootloader/unlock-your-device-a).
   This erases the phone and may void the Motorola warranty.

Do **not** lock the bootloader again while LineageOS is installed.

## 2. Install the recovery

```sh
adb reboot bootloader
fastboot getvar current-slot
```

This guide was tested with stock on slot `a`. The package then installs LineageOS to slot `b` and stock stays on slot `a`.
Continue only if the command prints `a`.

```sh
fastboot flash recovery_a recovery.img
fastboot reboot recovery
```

`fastboot boot recovery.img` does not work on this phone.

## 3. Install LineageOS

1. Select "Factory reset" > "Format data / factory reset". Touch does not work here, use the volume keys and the power key.
2. Select "Apply update" > "Apply from ADB" and run:

   ```sh
   adb sideload lineage-24.0-*-UNOFFICIAL-marvel.zip
   ```

3. Wait for "status 0" on the phone. After any other result do not reboot, the old system on slot `a` is still active.

## 4. Google apps (optional)

They must be installed **before** the first start.

1. Select "Advanced" > "Reboot to recovery".
2. Select "Apply update" > "Apply from ADB" and sideload the arm64 package of
   [MindTheGapps](https://github.com/MindTheGapps) for Android 17. Confirm the signature warning with "Yes".

## 5. Start

Select "Reboot system now". The first start takes a few minutes.
If LineageOS does not start, the bootloader returns to slot `a` after several failed attempts.
You can also switch back with `fastboot set_active a`. Stock then starts with empty data.
