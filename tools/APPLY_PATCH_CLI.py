#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import struct
from pathlib import Path

MAGIC = b"DQ8FBP1\0"
CHUNK = 8 * 1024 * 1024


def sha_file(p: Path) -> bytes:
    h = hashlib.sha256()
    size = p.stat().st_size
    done = 0
    with p.open("rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
            done += len(b)
            if done % (512 * 1024 * 1024) < CHUNK:
                print(f"  SHA {done * 100 // size:3d}%", flush=True)
    return h.digest()


def find_default_patch() -> Path:
    root = Path(__file__).resolve().parent.parent
    patch_dir = root / "patch"
    for name in ("DQ8_AR_FIXEDBYTE_v46.dq8p", "DQ8_AR_FIXEDBYTE_v45.dq8p"):
        candidate = patch_dir / name
        if candidate.is_file():
            return candidate
    local = Path(__file__).with_name("DQ8_AR_FIXEDBYTE_v45.dq8p")
    if local.is_file():
        return local
    dq8ps = sorted(patch_dir.glob("*.dq8p"))
    if dq8ps:
        return dq8ps[-1]
    raise SystemExit(f"Patch file (.dq8p) not found in {patch_dir}")


def main() -> int:
    ap = argparse.ArgumentParser(description="DQ8 Arabic FixedByte CLI Patcher")
    ap.add_argument("iso", type=Path, help="Clean Dragon Quest VIII (USA) ISO")
    ap.add_argument("-o", "--out", type=Path, help="Output patched ISO path")
    ap.add_argument("-p", "--patch", type=Path, help="Path to .dq8p patch file (auto-detected if omitted)")
    a = ap.parse_args()

    src = a.iso
    if not src.is_file():
        raise SystemExit(f"ISO not found: {src}")

    patch = a.patch if a.patch else find_default_patch()
    if not patch.is_file():
        raise SystemExit(f"Patch not found: {patch}")

    out = a.out or src.with_name(f"{src.stem}_{patch.stem}.iso")
    if src.resolve() == out.resolve():
        raise SystemExit("Output must differ from source")

    print(f"Patch: {patch}")
    with patch.open("rb") as p:
        if p.read(8) != MAGIC:
            raise SystemExit("Bad patch file")
        count, ss, osz = struct.unpack("<IQQ", p.read(20))
        srcsha = p.read(32)
        outsha = p.read(32)
        if src.stat().st_size != ss:
            raise SystemExit(f"Wrong ISO size: {src.stat().st_size} != {ss}")
        print("[1/4] Verifying clean USA ISO...")
        got = sha_file(src)
        if got != srcsha:
            raise SystemExit("Wrong source ISO. Use the clean Dragon Quest VIII USA retail ISO.")
        print("[2/4] Copying ISO...")
        shutil.copyfile(src, out)
        print(f"[3/4] Applying {count:,} fixed-size blocks...")
        with src.open("rb") as fs, out.open("r+b") as fo:
            for i in range(count):
                h = p.read(44)
                if len(h) != 44:
                    raise SystemExit("Patch truncated")
                off, n = struct.unpack("<QI", h[:12])
                oldh = h[12:44]
                new = p.read(n)
                if len(new) != n:
                    raise SystemExit("Patch payload truncated")
                fs.seek(off)
                old = fs.read(n)
                if hashlib.sha256(old).digest() != oldh:
                    raise SystemExit(f"Source block mismatch at 0x{off:X}")
                fo.seek(off)
                fo.write(new)
                if (i + 1) % 5000 == 0 or i + 1 == count:
                    print(f"  {i + 1:,}/{count:,}", flush=True)
            fo.flush()
            os.fsync(fo.fileno())
        if out.stat().st_size != osz:
            raise SystemExit("Output size changed unexpectedly")
        print("[4/4] Verifying final ISO...")
        got = sha_file(out)
        if got != outsha:
            try:
                out.unlink()
            except OSError:
                pass
            raise SystemExit("Final SHA256 mismatch; output removed")
        print("PASS")
        print("Output:", out)
        print("SHA256:", got.hex())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
