#!/usr/bin/env bash
#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#
# Build LineageOS for the motorola edge 70 fusion (marvel) from scratch.
#
# Usage: ./build.sh [sync] [firmware] [blobs] [rom]
# Without arguments all steps run in that order.
#
#   sync      repo init and repo sync, including the marvel repositories
#   firmware  download and verify the stock firmware
#   blobs     generate vendor/motorola/marvel from the stock firmware
#   rom       build the installable ZIP
#
# Environment:
#   TOP       source tree      (default: ./lineage)
#   FIRMWARE  firmware folder  (default: ./firmware)
#   JOBS      build jobs       (default: chosen by the build system)

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOP="$(realpath -m "${TOP:-$HERE/lineage}")"
FIRMWARE="$(realpath -m "${FIRMWARE:-$HERE/firmware}")"
JOBS="${JOBS:-}"
BUILD=A171WEH.36-31

die() { echo "error: $*" >&2; exit 1; }

need() {
    local tool
    for tool in "$@"; do
        command -v "$tool" > /dev/null || die "$tool is missing, see README.md"
    done
}

need_space() {
    local dir="$1" gb="$2" free
    mkdir -p "$dir"
    free=$(df --output=avail -BG "$dir" | tail -1 | tr -dc 0-9)
    [ "$free" -ge "$gb" ] || die "$dir needs $gb GB free, only $free GB left"
}

step_sync() {
    need repo git git-lfs
    [ -d "$TOP/.repo" ] || need_space "$TOP" 300
    mkdir -p "$TOP/.repo/local_manifests"
    cd "$TOP"
    [ -d .repo/manifests ] || repo init -u https://github.com/LineageOS/android.git \
        -b lineage-24.0 --git-lfs --no-clone-bundle
    cp "$HERE/marvel.xml" .repo/local_manifests/marvel.xml
    repo sync -c --no-clone-bundle
}

step_firmware() {
    need curl python3
    [ -d "$FIRMWARE" ] || need_space "$FIRMWARE" 12
    # Pinned on purpose, the blob list and the firmware images belong to this version
    python3 -Iu "$HERE/fwcheck-lolinet.py" --download "$FIRMWARE" \
        --build "$BUILD" --sums "$HERE/firmware.sha256"
}

step_blobs() {
    need python3 fsck.erofs
    [ -d "$TOP/device/motorola/marvel" ] || die "no source tree in $TOP, run the sync step first"
    step_firmware
    # The unpacked firmware is too large for a /tmp in RAM
    need_space "$FIRMWARE/tmp" 60
    cd "$TOP/device/motorola/marvel"
    TMPDIR="$FIRMWARE/tmp" ./extract-files.py "$FIRMWARE"/XT2605-1_MARVEL_*_"$BUILD"_*.zip
    [ -f "$TOP/vendor/motorola/marvel/marvel-vendor.mk" ] || die "blob extraction failed"
}

step_rom() {
    [ -f "$TOP/vendor/motorola/marvel/marvel-vendor.mk" ] || die "no blobs, run the blobs step first"
    cd "$TOP"
    # The AOSP scripts do not support errexit and nounset
    set +eu
    source build/envsetup.sh
    lunch lineage_marvel-cp2a-userdebug || die "lunch failed"
    m ${JOBS:+-j"$JOBS"} bacon || die "build failed"
    set -eu
    echo
    ls "$TOP"/out/target/product/marvel/lineage-*-marvel.zip | sort | tail -1
}

[ $# -gt 0 ] || set -- sync firmware blobs rom
for step in "$@"; do
    case "$step" in
        sync|firmware|blobs|rom) ;;
        -h|--help) sed -n '6,20s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exit ;;
        *) die "unknown step: $step" ;;
    esac
done
for step in "$@"; do
    echo "== $step"
    # Subshell, so that a cd does not leak into the next step
    ( "step_$step" )
done
