# Updating

There are no over-the-air updates for unofficial builds. Build a new ZIP and sideload it, your data is kept
as long as it is signed with the same keys.

```sh
./build.sh sync blobs rom
```

LineageOS must be installed from the recovery on slot `a`, so that it is written to slot `b` again and stock on slot `a` survives:

```sh
adb reboot bootloader
fastboot set_active a
fastboot reboot recovery
```

1. Select "Apply update" > "Apply from ADB" and run `adb sideload <zip>`. Wait for "status 0".
2. If you use Google apps, select "Advanced" > "Reboot to recovery" and sideload the package again.
3. Select "Reboot system now".

Do not start stock in between, it cannot use the data of LineageOS.
