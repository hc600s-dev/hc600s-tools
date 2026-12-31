# Changelog

## v1.0.0 — 2026-12-31

Initial public release.

- `extract_super.py`, `build-lineage-wsl.sh`, `make-super-wsl.sh`,
  `seed-hckeyboard-prefs.sh`, `gpsprobe/`.
- Scanner keycode/broadcast patch for LineageOS 18.1.
- `seed-hckeyboard-prefs.sh` now generates the prefs XML itself (no OEM file
  bundled). `make-super-wsl.sh` accepts `LINEAGE_DIR` / `SUPER_WORK_DIR`.
- Removed personal paths and other identifiers from scripts/docs.
