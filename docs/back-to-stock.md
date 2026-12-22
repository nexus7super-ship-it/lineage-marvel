# Back to stock

> [!WARNING]
> This path is **untested**. It erases all data.

If you followed the [installation guide](install.md), stock is still on slot `a`, except for the recovery.
LineageOS carries a newer security patch level than the stock firmware. The keys on the data partition may
therefore no longer work with stock, so it needs an empty data partition.

1. `adb reboot bootloader`
2. `fastboot set_active a`
3. `fastboot reboot recovery`, then "Factory reset" > "Format data / factory reset"
4. Select "Reboot system now".

To restore the stock recovery, flash `recovery.img` from the A171WEH.36-31 package with
`fastboot flash recovery_a recovery.img`.

- Never flash an older firmware than the one on the phone.
- Never run the `flashfile.xml` of the package blindly, it erases partitions.
- Do not lock the bootloader before stock starts and works completely.
