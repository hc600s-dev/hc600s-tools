# Changelog

## v1.0.1 — 2026-12-31

- Added `check-release.py`: release hygiene checker for repos, snapshots
  and `.tar.gz` archives (forbidden binaries, size limit, identifiers,
  required licence files, SHA256SUMS verification).
- Added `.github/workflows/check-release.yml` and expanded `.gitignore`.
- README/NOTICE: naming note (HC600S / SP-HC600S), explicit licence scope,
  OTA-not-supported pointer, no absolute compliance claims.

## v1.0.0 — 2026-12-31

Initial public release.

- `extract_super.py`, `build-lineage-wsl.sh`, `make-super-wsl.sh`,
  `seed-hckeyboard-prefs.sh`, `gpsprobe/`.
- Scanner keycode/broadcast patch for LineageOS 18.1.
- `seed-hckeyboard-prefs.sh` now generates the prefs XML itself (no OEM file
  bundled). `make-super-wsl.sh` accepts `LINEAGE_DIR` / `SUPER_WORK_DIR`.
- Removed personal paths and other identifiers from scripts/docs.
