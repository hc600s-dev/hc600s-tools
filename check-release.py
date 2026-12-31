#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The HC600S LineageOS Port Contributors
# SPDX-License-Identifier: Apache-2.0
"""Release hygiene checker for HC600S repositories and source snapshots.

Checks a repository working tree (or a plain directory, or a .tar.gz snapshot)
for files that must never be published:

  * OEM binaries / firmware / archives / keystores / logs (by extension or name)
  * oversized files (default limit: 512 KiB)
  * device-unique identifiers (serial numbers, MAC addresses, private IPs,
    personal Wi-Fi SSIDs, local machine paths, private keys, ...)
  * missing licence / provenance files for a known repository kind
  * stale or mismatching SHA256SUMS files (when present)

When the target is a git repository, every *tracked* file is checked too, so a
file that was committed before it was added to .gitignore is still reported.

Usage:
    python3 check-release.py --kind device .
    python3 check-release.py --kind tools .
    python3 check-release.py --kind docs .
    python3 check-release.py --kind org .
    python3 check-release.py --kind snapshot /path/to/HC600S-LineageOS/v1.0.1
    python3 check-release.py --kind snapshot /path/to/hc600s-v1.0.1-source.tar.gz

Exit status: 0 = clean, 1 = errors found, 2 = usage/environment error.
Standard library only (Python 3.8+).
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import tarfile
from pathlib import Path

FORBIDDEN_EXT = {
    ".apk", ".so", ".img", ".bin", ".elf", ".fw", ".pac", ".mbn",
    ".dex", ".odex", ".vdex", ".oat", ".jar", ".class",
    ".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".7z", ".rar",
    ".db", ".sqlite", ".sqlite3",
    ".keystore", ".jks", ".p12", ".pfx", ".pem", ".key", ".der",
    ".log", ".swp", ".bak",
}

FORBIDDEN_NAME_RES = [
    ("prebuilt-kernel", re.compile(r"(^|/)prebuilts/kernel$")),
    ("prebuilt-dtb", re.compile(r"(^|/)prebuilts/(dtb|dtbo)\.img$")),
    ("oem-helper-apk", re.compile(r"(^|/)HCKeyboardHelper\.apk$")),
    ("oem-nlscan-lib", re.compile(r"(^|/)libNlscan[^/]*\.so$")),
    ("preloader", re.compile(r"(^|/)preloader[^/]*\.bin$")),
]

TEXT_EXT = {
    ".md", ".txt", ".sh", ".py", ".java", ".mk", ".bp", ".prop", ".xml",
    ".te", ".rc", ".kl", ".patch", ".cfg", ".conf", ".json", ".yml", ".yaml",
    ".toml", ".gitignore", ".gitattributes", ".bat", ".ps1", ".csv",
}
TEXT_NAMES = {".gitignore", ".gitattributes", "LICENSE", "NOTICE", "README"}

SENSITIVE_RES = [
    ("device-serial", re.compile(r"\b[0-9A-Z]{2,8}HC600S[0-9]{6,}\b")),
    ("mac-address", re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")),
    ("private-ipv4", re.compile(
        r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")),
    ("windows-user-path", re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9_.-]+")),
    ("wsl-host-path", re.compile(r"/mnt/[a-z]/Users/")),
    # split literals so this file does not match itself
    ("personal-ssid", re.compile(r"Bug" + r"CODE|Si-" + r"iPhone")),
    ("private-key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    # domain label must start with a letter and end with a 2+ letter TLD, which
    # keeps HAL names such as audio@2.4-impl.so from being reported as e-mail.
    ("email-address", re.compile(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z][A-Za-z0-9-]*(?:\.[A-Za-z][A-Za-z0-9-]*)*\.[A-Za-z]{2,}\b")),
]

REQUIRED = {
    "device": ["LICENSE", "NOTICE", "PROVENANCE.md", "README.md", ".gitignore"],
    "tools": ["LICENSE", "NOTICE", "README.md", ".gitignore"],
    "docs": ["LICENSE", "README.md", ".gitignore",
             "LICENSES/GPL-2.0-only.txt", "LICENSES/Apache-2.0.txt"],
    "org": ["README.md", "profile/README.md", ".gitignore"],
    "snapshot": [],
    "any": [],
}

# Addresses or identifiers that are deliberately present in files that are
# *about* the check itself (this script, docs describing the rules).
SELF_NAMES = {"check-release.py"}

SKIP_DIRS = {".git", "__pycache__"}

DEFAULT_MAX_BYTES = 512 * 1024


class Report:
    def __init__(self) -> None:
        self.errors = []
        self.checked = 0

    def err(self, where: str, rule: str, detail: str = "") -> None:
        msg = f"ERROR {where}: [{rule}] {detail}".rstrip()
        self.errors.append(msg)

    def warn(self, where: str, rule: str, detail: str = "") -> None:
        print(f"WARN  {where}: [{rule}] {detail}".rstrip())

    def ok(self) -> bool:
        return not self.errors


def is_text_name(name: str, size: int) -> bool:
    p = Path(name)
    if p.suffix.lower() in TEXT_EXT or name in TEXT_NAMES or p.name in TEXT_NAMES:
        return True
    if p.suffix == "" and size <= 2 * 1024 * 1024:
        return True
    return False


def scan_text(rep: Report, where: str, text: str, allow_self: bool = False) -> None:
    for lineno, line in enumerate(text.splitlines(), 1):
        for rule, rx in SENSITIVE_RES:
            if rule == "email-address" and allow_self:
                continue
            m = rx.search(line)
            if m:
                # Keep the finding useful without echoing the full secret.
                sample = m.group(0)
                if len(sample) > 12:
                    sample = sample[:6] + "..." + sample[-4:]
                rep.err(f"{where}:{lineno}", rule, repr(sample))


def check_file(rep: Report, path: Path, label: str, max_bytes: int) -> None:
    rep.checked += 1
    name = path.name
    lower = name.lower()
    suffix = "".join(path.suffixes[-2:]).lower() if lower.endswith((".tar.gz", ".tar.bz2")) else path.suffix.lower()
    rel = label.replace("\\", "/")
    if suffix in FORBIDDEN_EXT or path.suffix.lower() in FORBIDDEN_EXT:
        rep.err(rel, "forbidden-extension", f"{suffix or path.suffix} ({path.stat().st_size} B if present)")
        return
    if lower in {"thumbs.db", ".ds_store"}:
        rep.err(rel, "os-noise", name)
        return
    for rule, rx in FORBIDDEN_NAME_RES:
        if rx.search(rel):
            rep.err(rel, rule, "")
            return
    try:
        size = path.stat().st_size
    except OSError as e:
        rep.err(rel, "unreadable", str(e))
        return
    if size > max_bytes:
        rep.err(rel, "oversized", f"{size} B > {max_bytes} B")
        return
    if not is_text_name(name, size):
        return
    try:
        data = path.read_bytes()
        if b"\x00" in data[:4096]:
            rep.warn(rel, "binary-content", "text extension but NUL bytes")
            return
        text = data.decode("utf-8")
    except (UnicodeDecodeError, OSError) as e:
        rep.warn(rel, "non-utf8-text", str(e))
        return
    scan_text(rep, rel, text, allow_self=name in SELF_NAMES)


def check_git_tracked(rep: Report, root: Path, max_bytes: int) -> None:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return
    for raw in out.split(b"\x00"):
        if not raw:
            continue
        rel = raw.decode("utf-8", "surrogateescape")
        p = root / rel
        if p.is_file():
            check_file(rep, p, rel, max_bytes)
        else:
            # tracked but deleted in working tree: check name rules only
            rep.warn(rel, "tracked-missing", "tracked in git but not on disk")
            for rule, rx in FORBIDDEN_NAME_RES:
                if rx.search(rel):
                    rep.err(rel, rule, "tracked path matches forbidden name")


def check_dir(rep: Report, root: Path, kind: str, max_bytes: int, verify_sums: bool) -> None:
    if not root.is_dir():
        rep.err(str(root), "not-a-directory", "")
        return
    for req in REQUIRED[kind]:
        if not (root / req).is_file():
            rep.err(req, "missing-required-file", f"kind={kind}")
    for p in sorted(root.rglob("*")):
        relp = p.relative_to(root)
        if any(part in SKIP_DIRS for part in relp.parts):
            continue
        if p.is_file():
            if kind == "snapshot" and p.name.lower().endswith((".tar.gz", ".tgz", ".tar")):
                # archives are expected deliverables in a snapshot directory
                rep.checked += 1
                check_tarball(rep, p, max_bytes)
            else:
                check_file(rep, p, relp.as_posix(), max_bytes)
    if (root / ".git").exists():
        check_git_tracked(rep, root, max_bytes)
    sums = root / "SHA256SUMS"
    if verify_sums and sums.is_file():
        verify_sha256sums(rep, root, sums)


def verify_sha256sums(rep: Report, root: Path, sums: Path) -> None:
    listed = set()
    for lineno, line in enumerate(sums.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            rep.err(f"{sums.name}:{lineno}", "bad-sha256sums-line", line[:60])
            continue
        want, rel = parts[0].lower(), parts[1].strip().lstrip("*")
        listed.add(rel.replace("\\", "/"))
        target = root / rel
        if not target.is_file():
            rep.err(f"{sums.name}:{lineno}", "sha256sums-missing-file", rel)
            continue
        h = hashlib.sha256()
        with open(target, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != want:
            rep.err(f"{sums.name}:{lineno}", "sha256sums-mismatch", rel)
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if p == sums or rel.startswith(".git/") or "__pycache__" in rel:
            continue
        if rel not in listed:
            rep.err(rel, "not-in-sha256sums", f"missing from {sums.name}")


def check_tarball(rep: Report, tar_path: Path, max_bytes: int) -> None:
    try:
        tf = tarfile.open(tar_path, "r:*")
    except (tarfile.TarError, OSError) as e:
        rep.err(tar_path.name, "bad-tarball", str(e))
        return
    seen = set()
    with tf:
        for m in tf.getmembers():
            name = m.name
            rep.checked += 1
            if name.startswith("/") or ".." in Path(name).parts:
                rep.err(name, "unsafe-tar-path", "")
                continue
            if ".git" in Path(name).parts or "__pycache__" in Path(name).parts:
                rep.err(name, "tar-forbidden-dir", "")
            if name in seen:
                rep.err(name, "tar-duplicate-entry", "")
            seen.add(name)
            if m.isdir():
                continue
            if not m.isfile():
                rep.err(name, "tar-non-regular-file", f"type={m.type!r}")
                continue
            base = Path(name)
            if base.name.lower() in {"thumbs.db", ".ds_store"}:
                rep.err(name, "os-noise", "")
            suffixes = "".join(base.suffixes[-2:]).lower() if base.name.lower().endswith((".tar.gz", ".tar.bz2")) else base.suffix.lower()
            if suffixes in FORBIDDEN_EXT or base.suffix.lower() in FORBIDDEN_EXT:
                rep.err(name, "forbidden-extension", base.suffix.lower())
                continue
            hit = False
            for rule, rx in FORBIDDEN_NAME_RES:
                if rx.search(name):
                    rep.err(name, rule, "")
                    hit = True
            if hit:
                continue
            if m.size > max_bytes:
                rep.err(name, "oversized", f"{m.size} B > {max_bytes} B")
                continue
            if not is_text_name(base.name, m.size):
                continue
            f = tf.extractfile(m)
            if f is None:
                continue
            data = f.read()
            if b"\x00" in data[:4096]:
                continue
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                rep.warn(name, "non-utf8-text", "")
                continue
            scan_text(rep, name, text, allow_self=base.name in SELF_NAMES)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", default=["."], help="files/directories to check (default: .)")
    ap.add_argument("--kind", choices=sorted(REQUIRED), default="any",
                    help="repository kind (controls required files)")
    ap.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES,
                    help=f"maximum allowed file size in bytes (default {DEFAULT_MAX_BYTES})")
    ap.add_argument("--no-sums", action="store_true",
                    help="do not verify SHA256SUMS files found in directories")
    args = ap.parse_args(argv)

    rep = Report()
    verify_sums = not args.no_sums
    for raw in args.paths or ["."]:
        p = Path(raw)
        if not p.exists():
            rep.err(str(p), "not-found", "")
            continue
        if p.is_dir():
            check_dir(rep, p.resolve(), args.kind, args.max_bytes, verify_sums)
        elif p.name.lower().endswith((".tar.gz", ".tgz", ".tar", ".tar.bz2", ".tar.xz")):
            check_tarball(rep, p, args.max_bytes)
        else:
            check_file(rep, p, p.name, args.max_bytes)

    print(f"checked {rep.checked} entries; {len(rep.errors)} error(s)")
    for line in rep.errors:
        print(line)
    return 0 if rep.ok() else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(2)
