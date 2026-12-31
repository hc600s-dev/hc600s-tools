#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The HC600S LineageOS Port Contributors
# SPDX-License-Identifier: Apache-2.0
"""List / extract logical partitions from an Android LP super image.

Pure Python 3 (no lpunpack / liblp needed). Reads the primary LP metadata
slot, validates the geometry / header / tables SHA-256 checksums, then either
prints the partition table (--list) or streams each linear extent into
<out_dir>/<partition_name>.img.

Tested against:
  HC600S Android 11 08-backups/hc600s/full-20261230/partitions/super.img
  (LP metadata 10.2, 6 partitions, 3 groups, 1 block device, 4096 B sectors)

Usage:
  python3 extract_super.py path/to/super.img --list
  python3 extract_super.py path/to/super.img --out ~/hc600s/dump/super
  python3 extract_super.py path/to/super.img --out DIR --only system_a,vendor_a
"""

import argparse
import hashlib
import os
import struct
import sys

SECTOR = 512
LP_PARTITION_RESERVED_BYTES = 4096
LP_METADATA_GEOMETRY_SIZE = 4096
LP_METADATA_GEOMETRY_MAGIC = 0x616C4467
LP_METADATA_HEADER_MAGIC = 0x414C5030
PRIMARY_GEOMETRY_OFFSET = LP_PARTITION_RESERVED_BYTES
BACKUP_GEOMETRY_OFFSET = PRIMARY_GEOMETRY_OFFSET + LP_METADATA_GEOMETRY_SIZE
PRIMARY_METADATA_OFFSET = BACKUP_GEOMETRY_OFFSET + LP_METADATA_GEOMETRY_SIZE


def _fail(msg):
    raise SystemExit("extract_super: " + msg)


def parse_geometry(f):
    f.seek(PRIMARY_GEOMETRY_OFFSET)
    g = f.read(LP_METADATA_GEOMETRY_SIZE)
    if len(g) < 52:
        _fail("short geometry")
    magic, struct_size = struct.unpack_from("<II", g, 0)
    if magic != LP_METADATA_GEOMETRY_MAGIC:
        _fail("bad LP geometry magic 0x%08x (not a raw LP super image?)" % magic)
    if struct_size < 52 or struct_size > LP_METADATA_GEOMETRY_SIZE:
        _fail("unexpected geometry struct_size %d" % struct_size)
    checksum = g[8:40]
    z = bytearray(g[:struct_size])
    z[8:40] = b"\0" * 32
    if hashlib.sha256(z).digest() != checksum:
        _fail("geometry checksum mismatch")
    max_size, slot_count, logical_block_size = struct.unpack_from("<III", g, 40)
    return {
        "struct_size": struct_size,
        "metadata_max_size": max_size,
        "metadata_slot_count": slot_count,
        "logical_block_size": logical_block_size,
    }


def parse_metadata(f, geom):
    f.seek(PRIMARY_METADATA_OFFSET)
    hdr = f.read(256)
    if len(hdr) < 256:
        _fail("short metadata header")
    magic, major, minor, header_size = struct.unpack_from("<IHHI", hdr, 0)
    if magic != LP_METADATA_HEADER_MAGIC:
        _fail("bad LP metadata header magic 0x%08x" % magic)
    if header_size < 128 or header_size > 4096:
        _fail("unexpected header_size %d" % header_size)

    header_checksum = hdr[12:44]
    tables_size = struct.unpack_from("<I", hdr, 44)[0]
    tables_checksum = hdr[48:80]

    hh = bytearray(hdr[:header_size])
    hh[12:44] = b"\0" * 32
    if hashlib.sha256(hh).digest() != header_checksum:
        _fail("metadata header checksum mismatch")
    if tables_size > geom["metadata_max_size"]:
        _fail("tables_size %d > metadata_max_size %d" % (tables_size, geom["metadata_max_size"]))

    tables = f.read(tables_size)
    if len(tables) != tables_size:
        _fail("short metadata tables")
    if hashlib.sha256(tables).digest() != tables_checksum:
        _fail("metadata tables checksum mismatch")

    desc = {}
    off = 80  # after flags/reserved? no: descriptors follow tables_checksum at 80
    for name in ("partitions", "extents", "groups", "block_devices"):
        if off + 12 > header_size:
            _fail("header too short for %s descriptor" % name)
        d_off, d_num, d_esize = struct.unpack_from("<III", hdr, off)
        desc[name] = (d_off, d_num, d_esize)
        off += 12

    def rows(key):
        d_off, d_num, d_esize = desc[key]
        out = []
        for i in range(d_num):
            b = tables[d_off + i * d_esize:d_off + (i + 1) * d_esize]
            if len(b) != d_esize:
                _fail("truncated %s table" % key)
            out.append(b)
        return out

    partitions = []
    for b in rows("partitions"):
        name = b[:36].split(b"\0", 1)[0].decode("utf-8", "replace")
        attr, first_extent, num_extents, group_index = struct.unpack_from("<IIII", b, 36)
        partitions.append({
            "name": name,
            "attributes": attr,
            "first_extent_index": first_extent,
            "num_extents": num_extents,
            "group_index": group_index,
        })

    extents = []
    for b in rows("extents"):
        num_sectors, target_type, target_data, target_source = struct.unpack_from("<QIQI", b, 0)
        extents.append({
            "num_sectors": num_sectors,
            "target_type": target_type,
            "target_data": target_data,
            "target_source": target_source,
        })

    groups = []
    for b in rows("groups"):
        name = b[:36].split(b"\0", 1)[0].decode("utf-8", "replace")
        flags, max_size = struct.unpack_from("<IQ", b, 36)
        groups.append({"name": name, "flags": flags, "maximum_size": max_size})

    block_devices = []
    for b in rows("block_devices"):
        first_logical_sector, alignment, alignment_offset, size = struct.unpack_from("<QIIQ", b, 0)
        name = b[24:60].split(b"\0", 1)[0].decode("utf-8", "replace")
        block_devices.append({
            "first_logical_sector": first_logical_sector,
            "alignment": alignment,
            "alignment_offset": alignment_offset,
            "size": size,
            "partition_name": name,
        })

    return {
        "major": major,
        "minor": minor,
        "header_size": header_size,
        "flags": struct.unpack_from("<I", hdr, 128)[0] if header_size >= 132 else None,
        "partitions": partitions,
        "extents": extents,
        "groups": groups,
        "block_devices": block_devices,
    }


def partition_layout(meta):
    """Return [(name, sectors, [(kind, src_sector, sectors), ...]), ...]."""
    out = []
    for p in meta["partitions"]:
        exts = []
        total = 0
        for e in meta["extents"][p["first_extent_index"]:p["first_extent_index"] + p["num_extents"]]:
            if e["target_type"] == 0:  # linear
                exts.append(("linear", e["target_data"], e["num_sectors"]))
            elif e["target_type"] == 1:  # zero
                exts.append(("zero", 0, e["num_sectors"]))
            else:
                _fail("partition %s has unknown extent type %d" % (p["name"], e["target_type"]))
            total += e["num_sectors"]
        out.append((p["name"], total, exts))
    return out


def print_list(meta, geom):
    print("LP metadata %d.%d  header_size=%d  metadata_max_size=%d  slots=%d  logical_block_size=%d"
          % (meta["major"], meta["minor"], meta["header_size"], geom["metadata_max_size"],
             geom["metadata_slot_count"], geom["logical_block_size"]))
    for i, g in enumerate(meta["groups"]):
        print("group[%d] %-16s max_size=%d (%d MiB) flags=%d"
              % (i, g["name"], g["maximum_size"], g["maximum_size"] // 1048576, g["flags"]))
    for i, b in enumerate(meta["block_devices"]):
        print("blockdev[%d] %-10s first_logical_sector=%d size=%d alignment=%d/%d"
              % (i, b["partition_name"], b["first_logical_sector"], b["size"],
                 b["alignment"], b["alignment_offset"]))
    print()
    print("%-12s %14s %14s %-8s %s" % ("partition", "bytes", "sectors", "group", "extents (kind:sector+sectors)"))
    for p in meta["partitions"]:
        name = p["name"]
        total = 0
        exts = []
        for e in meta["extents"][p["first_extent_index"]:p["first_extent_index"] + p["num_extents"]]:
            kind = {0: "lin", 1: "zero"}.get(e["target_type"], "?%d" % e["target_type"])
            exts.append("%s:%d+%d" % (kind, e["target_data"], e["num_sectors"]))
            total += e["num_sectors"]
        grp = meta["groups"][p["group_index"]]["name"] if meta["groups"] else "?"
        print("%-12s %14d %14d %-8s %s" % (name, total * SECTOR, total, grp, ", ".join(exts) or "-"))


def extract(f, meta, out_dir, only=None):
    os.makedirs(out_dir, exist_ok=True)
    for name, total_sectors, exts in partition_layout(meta):
        if only and name not in only:
            continue
        path = os.path.join(out_dir, name + ".img")
        with open(path, "wb") as out:
            for kind, src_sector, sectors in exts:
                remain = sectors * SECTOR
                if kind == "zero":
                    chunk = b"\0" * (8 * 1024 * 1024)
                    while remain:
                        n = min(remain, len(chunk))
                        out.write(chunk[:n])
                        remain -= n
                    continue
                f.seek(src_sector * SECTOR)
                while remain:
                    chunk = f.read(min(remain, 8 * 1024 * 1024))
                    if not chunk:
                        _fail("unexpected EOF while extracting %s" % name)
                    out.write(chunk)
                    remain -= len(chunk)
        h = hashlib.sha256()
        with open(path, "rb") as r:
            for chunk in iter(lambda: r.read(8 * 1024 * 1024), b""):
                h.update(chunk)
        print("%-12s %14d bytes  sha256=%s  -> %s" % (name, total_sectors * SECTOR, h.hexdigest(), path))


def main():
    ap = argparse.ArgumentParser(description="List or extract LP logical partitions from super.img")
    ap.add_argument("super_img")
    ap.add_argument("--list", action="store_true", help="print partition table only")
    ap.add_argument("--out", help="output directory for extracted <name>.img")
    ap.add_argument("--only", help="comma separated partition names to extract")
    args = ap.parse_args()

    with open(args.super_img, "rb") as f:
        geom = parse_geometry(f)
        meta = parse_metadata(f, geom)
        print_list(meta, geom)
        if args.out and not args.list:
            only = set(args.only.split(",")) if args.only else None
            extract(f, meta, os.path.expanduser(args.out), only)
        elif not args.list and not args.out:
            _fail("nothing to do: pass --list and/or --out DIR")


if __name__ == "__main__":
    sys.exit(main())
