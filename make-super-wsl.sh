#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 The HC600S LineageOS Port Contributors
# SPDX-License-Identifier: Apache-2.0
#
# Build a flashable sparse super image from LineageOS 18.1 build outputs.
#
# Usage:
#   VENDOR_RAW=/path/to/stock_vendor_a.img bash make-super-wsl.sh super_new6
#
# Environment:
#   LINEAGE_DIR     LineageOS tree (default: $HOME/android/lineage)
#   SUPER_WORK_DIR  working/output dir (default: $HOME/hc600s-scan)
#   VENDOR_RAW      stock vendor_a raw image (required; 304,119,808 B)
#
# Output: $SUPER_WORK_DIR/<name>_sparse.img
# Layout: 4 GiB super, metadata 64 KiB, 3 slots, virtual-A/B,
# groups main_a/main_b 4,292,870,144, system/vendor/product/system_ext in main_a.
set -euo pipefail

NAME="${1:-hc600s}"
LINEAGE_DIR="${LINEAGE_DIR:-$HOME/android/lineage}"
B="$LINEAGE_DIR/out/host/linux-x86/bin"
O="$LINEAGE_DIR/out/target/product/hc600s"
S="${SUPER_WORK_DIR:-$HOME/hc600s-scan}"
VENDOR="${VENDOR_RAW:?set VENDOR_RAW to your own stock vendor_a.img}"
OUT="$S/${NAME}_sparse.img"

test -x "$B/lpmake" || { echo "missing $B/lpmake (build LineageOS first)" >&2; exit 1; }
test -f "$VENDOR" || { echo "missing vendor raw: $VENDOR" >&2; exit 1; }
mkdir -p "$S"

"$B/simg2img" "$O/system.img"     "$S/system_${NAME}.raw"
"$B/simg2img" "$O/product.img"    "$S/product_${NAME}.raw"
"$B/simg2img" "$O/system_ext.img" "$S/system_ext_${NAME}.raw"

SYS=$(stat -c %s "$S/system_${NAME}.raw")
PROD=$(stat -c %s "$S/product_${NAME}.raw")
SEXT=$(stat -c %s "$S/system_ext_${NAME}.raw")
VEND=$(stat -c %s "$VENDOR")
echo "sizes: system=$SYS vendor=$VEND product=$PROD system_ext=$SEXT"

"$B/lpmake" \
  --device-size=4294967296 \
  --metadata-size=65536 \
  --metadata-slots=3 \
  --block-size=4096 \
  --group=main_a:4292870144 \
  --group=main_b:4292870144 \
  --partition=system_a:readonly:$SYS:main_a \
  --partition=vendor_a:readonly:$VEND:main_a \
  --partition=product_a:readonly:$PROD:main_a \
  --partition=system_ext_a:readonly:$SEXT:main_a \
  --image=system_a="$S/system_${NAME}.raw" \
  --image=vendor_a="$VENDOR" \
  --image=product_a="$S/product_${NAME}.raw" \
  --image=system_ext_a="$S/system_ext_${NAME}.raw" \
  --virtual-ab \
  --sparse \
  --output="$OUT"

ls -l "$OUT"
sha256sum "$OUT"
