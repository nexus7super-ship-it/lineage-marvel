# LineageOS 24.0 for the motorola edge 70 fusion (marvel)

Unofficial LineageOS port (Android 17) for the motorola edge 70 fusion, model XT2605-1.
This repository holds the build script and the documentation. The code is in:

| Repository | Content |
|---|---|
| [android_device_motorola_marvel](https://github.com/nexus7super-ship-it/android_device_motorola_marvel) | Device tree |
| [android_kernel_motorola_sm7635](https://github.com/nexus7super-ship-it/android_kernel_motorola_sm7635) | Kernel |
| [android_kernel_motorola_sm7635-modules](https://github.com/nexus7super-ship-it/android_kernel_motorola_sm7635-modules) | Kernel modules |
| [android_kernel_motorola_sm7635-devicetrees](https://github.com/nexus7super-ship-it/android_kernel_motorola_sm7635-devicetrees) | Device trees (DT) |

**No stock firmware, vendor blobs or prebuilt ROMs are distributed here.** The build
script downloads the stock firmware from the lolinet mirror and generates the vendor
files on your computer. A finished ZIP contains those files, so keep it to yourself.

## Documentation

- [Device information and known limitations](docs/device.md)
- [Installation](docs/install.md)
- [Updating](docs/update.md)
- [Back to stock](docs/back-to-stock.md)

## Building

You need a 64-bit Linux system with about 400 GB of free disk space. Install the packages from the
[LineageOS build guide](https://wiki.lineageos.org/devices/FP6/build/) and additionally
`curl`, `erofs-utils`, `git-lfs`, `python3` and `repo`. Then run:

```sh
git clone https://github.com/nexus7super-ship-it/lineage-marvel.git
cd lineage-marvel
./build.sh
```

The script runs four steps, which can also be started one by one, for example `./build.sh blobs rom`:

| Step | What it does |
|---|---|
| `sync` | Downloads the LineageOS source and the four repositories above |
| `firmware` | Downloads the stock firmware A171WEH.36-31 (10.4 GB) and checks the SHA256 of every file in it |
| `blobs` | Generates `vendor/motorola/marvel` from the firmware |
| `rom` | Builds the ZIP and prints its path |

- The mirror can be very slow. An interrupted download is resumed when you start the script again.
  You can also place the package in `firmware/` yourself, keeping its original file name.
- The firmware version is fixed. The blob list and the firmware images belong to exactly this version.
- Builds are signed with the public test keys. See the
  [LineageOS wiki](https://wiki.lineageos.org/signing_builds) for using your own.
- `./build.sh --help` lists the options.

## License

The files in this repository are licensed under the [Apache License 2.0](LICENSE).
The other repositories carry their own licenses. This is not an official LineageOS build
and is not affiliated with LineageOS or Motorola.
