# hc600s-tools

Helper scripts, release-hygiene checks and framework patches for the
**HC600S LineageOS 18.1 port** (unofficial; Sunpn catalogue name for the
same family: **SP-HC600S**). Companion repositories:

- `android_device_hc_hc600s` — device tree (`device/hc/hc600s`)
- `hc600s-docs` — analysis, build/flash guides, test matrix, kernel research

## Contents

| Path | Purpose |
|---|---|
| `extract_super.py` | Pure-Python Android LP `super.img` parser: `--list` table, `--out DIR` extract logical partitions (validates geometry/header/tables SHA-256). |
| `build-lineage-wsl.sh` | Run inside WSL: `lunch lineage_hc600s-userdebug`, build `bootimage systemimage productimage systemextimage`. Override `LINEAGE_DIR` / `JOBS`. |
| `make-super-wsl.sh` | `simg2img` build outputs + stock `vendor_a` → sparse 4 GiB `super` image via `lpmake` (`VENDOR_RAW=... bash make-super-wsl.sh <name>`). |
| `seed-hckeyboard-prefs.sh` | `adb root` + write `hcKeyBoard.xml` prefs for `com.hc.hckeyboardhelper` on a fresh install (enables the scanner helper). |
| `patches/0001-hc600s-scan-keycodes-and-broadcast.patch` | Adds `AKEYCODE_SCAN/PTT/SCAN_1/SCAN_2` (289–292), labels, `LAST_KEYCODE`, and PhoneWindowManager broadcasts used by the stock helper. Apply from the LineageOS 18.1 tree root with `git apply` or `patch -p1`. |
| `check-release.py` | Release hygiene checker: flags OEM binaries/archives/keystores, oversized files, device serials/MACs/private IPs/SSIDs/local paths/private keys, missing licence files, bad `SHA256SUMS`, and scans `.tar.gz` snapshots. |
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
Prebuilt ROM images are not distributed; **OTA is not supported** (see
`hc600s-docs/FLASHING.md` and `TEST-MATRIX.md`).

## Before committing or publishing

Run the release checker from the root of each repository and on every
snapshot folder before uploading:

```bash
# inside the device tree / tools / docs repo
python3 /path/to/hc600s-tools/check-release.py --kind device .   # or tools / docs

# on a 123pan-style snapshot directory (verifies SHA256SUMS and the tar.gz)
python3 /path/to/hc600s-tools/check-release.py --kind snapshot /path/to/HC600S-LineageOS/v1.0.1
python3 /path/to/hc600s-tools/check-release.py --kind snapshot /path/to/hc600s-v1.0.1-source.tar.gz
```

The three repositories run the same check in GitHub Actions
(`.github/workflows/check-release.yml`) on push and pull request. The
checker is a safety net, not a substitute for reviewing `git diff` and
`git status --ignored`.

## Notes

- `extract_super.py` expects a raw (not sparse) `super.img`; convert sparse
  images with `simg2img` first.
- `make-super-wsl.sh` expects `lpmake`/`simg2img` under
  `$LINEAGE_DIR/out/host/linux-x86/bin` and build outputs under
  `$LINEAGE_DIR/out/target/product/hc600s/`.
- Do not commit OEM binaries, extracted files, logs, keys or backups.
  The scripts here only operate on files you supply from your own device.

## License

Original code in this repository (scripts, checker): **Apache-2.0**
(`LICENSE`; third-party notices in `NOTICE`). The framework patch modifies
AOSP/LineageOS code under Apache-2.0 and is distributed under Apache-2.0.
No OEM binaries are part of this repository.
