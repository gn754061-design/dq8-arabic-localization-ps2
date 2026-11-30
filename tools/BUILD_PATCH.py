#!/usr/bin/env python3
"""
DQ8 Arabic FixedByte Patch Builder (DQ8FBP1).
Builds a verified .dq8p patch from:
  - Clean USA ISO (Dragon Quest VIII - Journey of the Cursed King (USA).iso)
  - Base .dq8p overlay (e.g. patch/DQ8_AR_FIXEDBYTE_v45.dq8p) preserving all font/UI/locked blocks
  - Updated Master CSV (only re-encodes rows modified relative to base CSV, or all rows with --full)
"""
from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
import json
import struct
import sys
from pathlib import Path

from dq8_codec import DQ8Codec

MAGIC = b"DQ8FBP1\0"
CHUNK = 8 * 1024 * 1024


def load_dq8p(patch_path: Path):
    with patch_path.open("rb") as f:
        if f.read(8) != MAGIC:
            raise RuntimeError(f"Invalid DQ8P magic in {patch_path}")
        count, src_size, out_size = struct.unpack("<IQQ", f.read(20))
        src_sha = f.read(32)
        out_sha = f.read(32)
        blocks: list[tuple[int, bytes]] = []
        for _ in range(count):
            h = f.read(44)
            if len(h) != 44:
                raise RuntimeError("Truncated DQ8P header")
            off, n = struct.unpack("<QI", h[:12])
            data = f.read(n)
            if len(data) != n:
                raise RuntimeError("Truncated DQ8P payload")
            blocks.append((off, data))
    return {
        "src_size": src_size,
        "out_size": out_size,
        "src_sha": src_sha,
        "out_sha": out_sha,
        "blocks": blocks,
    }


def read_overlay(iso_f, blocks: list[tuple[int, bytes]], starts: list[int], off: int, length: int) -> bytes:
    iso_f.seek(off)
    buf = bytearray(iso_f.read(length))
    idx = bisect.bisect_right(starts, off) - 1
    if idx < 0:
        idx = 0
    while idx < len(blocks):
        boff, bnew = blocks[idx]
        bn = len(bnew)
        if boff >= off + length:
            break
        if boff + bn > off:
            s = max(off, boff)
            e = min(off + length, boff + bn)
            buf[s - off : e - off] = bnew[s - boff : e - boff]
        idx += 1
    return bytes(buf)


def merge_overlays(base_blocks: list[tuple[int, bytes]], updates: list[tuple[int, bytes]]) -> list[tuple[int, bytes]]:
    """Apply ordered updates on top of base_blocks and return sorted non-overlapping blocks."""
    # Represent all intervals as [start, end) -> bytearray, applying base then updates in order.
    # Since total patched bytes ~3.2 MB, interval merging is fast and exact.
    intervals: list[list] = []  # [start, bytearray]

    def apply_write(off: int, data: bytes):
        end = off + len(data)
        if not data:
            return
        # Find overlapping/adjacent intervals
        new_intervals = []
        inserted = False
        cur_s, cur_buf = off, bytearray(data)
        for s, buf in intervals:
            e = s + len(buf)
            if e < cur_s:
                new_intervals.append([s, buf])
            elif s > cur_s + len(cur_buf):
                if not inserted:
                    new_intervals.append([cur_s, cur_buf])
                    inserted = True
                new_intervals.append([s, buf])
            else:
                # Overlap or adjacent: merge while letting cur_buf (newer) overwrite old buf!
                ms = min(s, cur_s)
                me = max(e, cur_s + len(cur_buf))
                merged = bytearray(me - ms)
                merged[s - ms : e - ms] = buf
                merged[cur_s - ms : cur_s + len(cur_buf) - ms] = cur_buf
                cur_s, cur_buf = ms, merged
        if not inserted:
            new_intervals.append([cur_s, cur_buf])
        intervals[:] = new_intervals

    for off, data in sorted(base_blocks, key=lambda x: x[0]):
        apply_write(off, data)
    for off, data in updates:
        apply_write(off, data)

    return [(s, bytes(buf)) for s, buf in intervals]


def compute_patched_iso_sha256(iso_path: Path, blocks: list[tuple[int, bytes]]) -> tuple[bytes, bytes]:
    """Stream clean ISO once, computing both source_sha256 and patched output_sha256 without copying 4.18GB."""
    src_h = hashlib.sha256()
    out_h = hashlib.sha256()
    bidx = 0
    nb = len(blocks)
    pos = 0
    with iso_path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            src_h.update(chunk)
            cend = pos + len(chunk)
            # Check if any block overlaps [pos, cend)
            while bidx < nb and blocks[bidx][0] + len(blocks[bidx][1]) <= pos:
                bidx += 1
            if bidx < nb and blocks[bidx][0] < cend:
                patched = bytearray(chunk)
                j = bidx
                while j < nb and blocks[j][0] < cend:
                    boff, bdata = blocks[j]
                    s = max(pos, boff)
                    e = min(cend, boff + len(bdata))
                    patched[s - pos : e - pos] = bdata[s - boff : e - boff]
                    j += 1
                out_h.update(patched)
            else:
                out_h.update(chunk)
            pos = cend
    return src_h.digest(), out_h.digest()


def write_dq8p(
    out_patch: Path,
    iso_path: Path,
    blocks: list[tuple[int, bytes]],
    src_sha: bytes,
    out_sha: bytes,
):
    iso_size = iso_path.stat().st_size
    # Trim any blocks that are identical to clean ISO
    final_blocks: list[tuple[int, bytes, bytes]] = []
    with iso_path.open("rb") as fs:
        for off, new_data in blocks:
            fs.seek(off)
            old_data = fs.read(len(new_data))
            if old_data == new_data:
                continue
            final_blocks.append((off, hashlib.sha256(old_data).digest(), new_data))

    out_patch.parent.mkdir(parents=True, exist_ok=True)
    with out_patch.open("wb") as p:
        p.write(MAGIC)
        p.write(struct.pack("<IQQ", len(final_blocks), iso_size, iso_size))
        p.write(src_sha)
        p.write(out_sha)
        for off, old_h, new_data in final_blocks:
            p.write(struct.pack("<QI", off, len(new_data)))
            p.write(old_h)
            p.write(new_data)
    return len(final_blocks)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="Build verified DQ8 Arabic FixedByte (.dq8p) patch")
    ap.add_argument("--iso", type=Path, default=root / "Dragon Quest VIII - Journey of the Cursed King (USA).iso")
    ap.add_argument("--base-patch", type=Path, default=root / "patch" / "DQ8_AR_FIXEDBYTE_v45.dq8p")
    ap.add_argument("--base-csv", type=Path, default=root / "assets" / "text" / "DQ8_TEXT_SOURCE_MASTER_v45.csv")
    ap.add_argument("--new-csv", type=Path, required=True, help="Updated Master CSV")
    ap.add_argument("--tbl", type=Path, default=root / "assets" / "tbl" / "tbl_USER_CORRECT_144.txt")
    ap.add_argument("--out-patch", type=Path, required=True, help="Output .dq8p path")
    ap.add_argument("--version-name", default="DQ8 Arabic FixedByte v46")
    ap.add_argument("--dry-run", action="store_true", help="Validate encoding only without writing .dq8p")
    a = ap.parse_args()

    codec = DQ8Codec(a.tbl)
    base = load_dq8p(a.base_patch)
    base_blocks = sorted(base["blocks"], key=lambda x: x[0])
    starts = [b[0] for b in base_blocks]

    with a.base_csv.open("r", encoding="utf-8-sig", newline="") as f:
        base_rows = list(csv.DictReader(f))
    with a.new_csv.open("r", encoding="utf-8-sig", newline="") as f:
        new_rows = list(csv.DictReader(f))

    if len(base_rows) != len(new_rows):
        raise SystemExit(f"Row count mismatch: base={len(base_rows)} vs new={len(new_rows)}")

    updates: list[tuple[int, bytes]] = []
    errors: list[str] = []
    changed_count = 0

    with a.iso.open("rb") as iso_f:
        for idx, (br, nr) in enumerate(zip(base_rows, new_rows)):
            if nr["inject"].lower() != "yes":
                continue
            if br["arabic_final"] == nr["arabic_final"]:
                continue
            changed_count += 1
            off = int(nr["source_offset"])
            ab = int(nr["allocated_bytes"])
            enc = nr["encoding"]
            existing = read_overlay(iso_f, base_blocks, starts, off, ab)
            try:
                encoded = codec.encode_row(enc, nr["arabic_final"], ab, existing_slot=existing)
                updates.append((off, encoded))
            except Exception as e:
                errors.append(f"Row {idx+2} ({nr['source_id']}, {enc}, {ab}B): {e}")

    print(f"Changed rows: {changed_count:,} | Encoded OK: {len(updates):,} | Errors: {len(errors)}")
    if errors:
        for e in errors[:25]:
            print("  ERROR:", e)
        return 1

    if a.dry_run:
        print("DRY-RUN PASS")
        return 0

    print("Merging overlays...")
    merged = merge_overlays(base_blocks, updates)
    print(f"Merged blocks: {len(merged):,} (base was {len(base_blocks):,})")

    print("Computing source & output ISO SHA-256 (streaming)...")
    src_sha, out_sha = compute_patched_iso_sha256(a.iso, merged)
    if src_sha != base["src_sha"]:
        raise SystemExit(f"Source ISO SHA256 mismatch! Got {src_sha.hex()}")

    print(f"Writing {a.out_patch}...")
    written = write_dq8p(a.out_patch, a.iso, merged, src_sha, out_sha)
    print(f"PASS! Written {written:,} blocks.")
    print(f"  Source SHA256: {src_sha.hex()}")
    print(f"  Output SHA256: {out_sha.hex()}")

    info_path = a.out_patch.with_name("PATCH_INFO.json")
    info = {
        "name": a.version_name,
        "source_sha256": src_sha.hex(),
        "output_sha256": out_sha.hex(),
        "iso_size": a.iso.stat().st_size,
        "patch_records": written,
        "updated_text_rows": changed_count,
        "base": "v45",
    }
    info_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Updated {info_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
