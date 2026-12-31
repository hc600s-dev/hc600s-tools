# hc600s-tools

Helper scripts and framework patches for the **HC600S LineageOS 18.1 port**
(unofficial). Companion repositories:

- `android_device_hc_hc600s` — device tree (`device/hc/hc600s`)
- `hc600s-docs` — analysis, build/flash guides, kernel research

## Contents

| Path | Purpose |
|---|---|
| `extract_super.py` | Pure-Python Android LP `super.img` parser: `--list` table, `--out DIR` extract logical partitions (validates geometry/header/tables SHA-256). |
| `build-lineage-wsl.sh` | Run inside WSL: `lunch lineage_hc600s-userdebug`, build `bootimage systemimage productimage systemextimage`. Override `LINEAGE_DIR` / `JOBS`. |
| `make-super-wsl.sh` | `simg2img` build outputs + stock `vendor_a` → sparse 4 GiB `super` image via `lpmake` (`VENDOR_RAW=... bash make-super-wsl.sh <name>`). |
| `seed-hckeyboard-prefs.sh` | `adb root` + write `hcKeyBoard.xml` prefs for `com.hc.hckeyboardhelper` on a fresh install (enables the scanner helper). |
| `patches/0001-hc600s-scan-keycodes-and-broadcast.patch` | Adds `AKEYCODE_SCAN/PTT/SCAN_1/SCAN_2` (289–292), labels, `LAST_KEYCODE`, and PhoneWindowManager broadcasts used by the stock helper. Apply from the LineageOS 18.1 tree root with `git apply` or `patch -p1`. |
| `gpsprobe/` | `app_process` GNSS probe (no APK install); see `gpsprobe/README.md`. |

## Typical use

```bash
# 1) inspect / extract a stock dump you own
python3 extract_super.py /path/to/super.img --list
python3 extract_super.py /path/to/super.img --out /path/to/dump/super --only vendor_a

# 2) build (device tree + extracted prebuilts already in place)
LINEAGE_DIR=$HOME/android/lineage bash build-lineage-wsl.sh

# 3) package super with stock vendor
VENDOR_RAW=/path/to/dump/super/vendor_a.img \
LINEAGE_DIR=$HOME/android/lineage \
bash make-super-wsl.sh hc600s
```

The device tree's `extract-prebuilts.py` and `extract-files.sh` live in
`android_device_hc_hc600s`. Full instructions: `hc600s-docs/BUILDING.md`.

## Notes

- `extract_super.py` expects a raw (not sparse) `super.img`; convert sparse
  images with `simg2img` first.
- `make-super-wsl.sh` expects `lpmake`/`simg2img` under
  `$LINEAGE_DIR/out/host/linux-x86/bin` and build outputs under
  `$LINEAGE_DIR/out/target/product/hc600s/`.
- No OEM binaries are included in this repository. Do not add any.

## License

Apache-2.0. The framework patch applies to AOSP/LineageOS code under
Apache-2.0; the patch itself is released under the same license.
