#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 The HC600S LineageOS Port Contributors
# SPDX-License-Identifier: Apache-2.0
#
# Build LineageOS 18.1 for hc600s inside a WSL2 distro.
#
# From Windows:
#   wsl -d hc600s-build -u builder -- bash /path/to/hc600s-tools/build-lineage-wsl.sh
#
# Environment overrides:
#   LINEAGE_DIR=/home/builder/android/lineage   JOBS=12
#
# Prereqs (done once):
#   - $LINEAGE_DIR  (repo init -b lineage-18.1 + repo sync)
#   - $LINEAGE_DIR/device/hc/hc600s  (this project's device tree + extracted files)
#   - /swapfile 8G (optional; this script tries to enable it)
set -eo pipefail

JOBS="${JOBS:-12}"
LINEAGE_DIR="${LINEAGE_DIR:-/home/builder/android/lineage}"
DEVICE_DIR="$LINEAGE_DIR/device/hc/hc600s"

sudo swapon /swapfile 2>/dev/null || true

if [ ! -f "$DEVICE_DIR/BoardConfig.mk" ]; then
    echo "device tree missing: $DEVICE_DIR" >&2
    exit 1
fi

cd "$LINEAGE_DIR"
export LC_ALL=C
export USE_CCACHE=0

# shellcheck disable=SC1091
source build/envsetup.sh
lunch lineage_hc600s-userdebug

echo "=== building bootimage ==="
mka -j"$JOBS" bootimage
echo "=== building system/product/system_ext images ==="
mka -j"$JOBS" systemimage productimage systemextimage
echo "=== done ==="
ls -lh "$LINEAGE_DIR/out/target/product/hc600s/"*.img
