#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import queue
import struct
import subprocess
import sys
import threading
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_TITLE = "DQ8 Arabic PC Patch Studio v46"
MAGIC = b"DQ8FBP1\0"
CHUNK = 8 * 1024 * 1024
ROOT = Path(__file__).resolve().parent
PATCH = ROOT / "patch" / "DQ8_AR_FIXEDBYTE_v46.dq8p"
PATCH_INFO = ROOT / "patch" / "PATCH_INFO.json"
MANIFEST = ROOT / "ASSET_MANIFEST.json"


def sha256_file(path: Path, progress=None, stage="SHA") -> bytes:
    h = hashlib.sha256()
    total = path.stat().st_size
    done = 0
    with path.open("rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
            done += len(b)
            if progress:
                progress(done, total, stage)
    return h.digest()


def read_patch_header(path: Path):
    with path.open("rb") as f:
        if f.read(8) != MAGIC:
            raise RuntimeError("ملف الباتش غير صالح أو تالف.")
        count, src_size, out_size = struct.unpack("<IQQ", f.read(20))
        src_sha = f.read(32)
        out_sha = f.read(32)
    return {
        "count": count,
        "src_size": src_size,
        "out_size": out_size,
        "src_sha": src_sha,
        "out_sha": out_sha,
    }


def verify_assets() -> list[str]:
    if not MANIFEST.is_file():
        return ["ASSET_MANIFEST.json غير موجود"]
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    errors = []
    for rel, expected in data.get("files", {}).items():
        p = ROOT / rel
        if not p.is_file():
            errors.append(f"مفقود: {rel}")
            continue
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got.lower() != expected.lower():
            errors.append(f"بصمة مختلفة: {rel}")
    return errors


def copy_with_progress(src: Path, dst: Path, progress=None):
    total = src.stat().st_size
    done = 0
    with src.open("rb") as fi, dst.open("wb") as fo:
        while True:
            b = fi.read(CHUNK)
            if not b:
                break
            fo.write(b)
            done += len(b)
            if progress:
                progress(done, total, "COPY")
        fo.flush()
        os.fsync(fo.fileno())


def verify_source_iso(src: Path, progress=None):
    hdr = read_patch_header(PATCH)
    if not src.is_file():
        raise RuntimeError(f"ملف ISO غير موجود:\n{src}")
    if src.stat().st_size != hdr["src_size"]:
        raise RuntimeError(
            f"حجم ISO غير صحيح: {src.stat().st_size:,} بايت\n"
            f"المطلوب: {hdr['src_size']:,} بايت\n"
            "استخدم Dragon Quest VIII USA Retail الأصلي النظيف."
        )
    got = sha256_file(src, progress, "SOURCE_SHA")
    if got != hdr["src_sha"]:
        raise RuntimeError(
            "بصمة ISO لا تطابق النسخة الأصلية المطلوبة.\n"
            f"SHA256 الحالي: {got.hex()}\n"
            f"SHA256 المطلوب: {hdr['src_sha'].hex()}"
        )
    return hdr


def apply_patch(src: Path, out: Path, progress=None, log=None):
    hdr = verify_source_iso(src, progress)
    if src.resolve() == out.resolve():
        raise RuntimeError("ملف الناتج يجب أن يختلف عن ملف ISO الأصلي.")
    if out.exists():
        out.unlink()

    if log:
        log("[2/4] نسخ ISO الأصلي إلى ملف جديد...")
    copy_with_progress(src, out, progress)

    if log:
        log(f"[3/4] تطبيق {hdr['count']:,} كتلة Fixed-byte...")
    with PATCH.open("rb") as p:
        p.seek(8 + 20 + 32 + 32)
        with src.open("rb") as fs, out.open("r+b") as fo:
            for i in range(hdr["count"]):
                h = p.read(44)
                if len(h) != 44:
                    raise RuntimeError("ملف الباتش مقطوع.")
                off, n = struct.unpack("<QI", h[:12])
                old_hash = h[12:44]
                new = p.read(n)
                if len(new) != n:
                    raise RuntimeError("بيانات الباتش مقطوعة.")
                fs.seek(off)
                old = fs.read(n)
                if hashlib.sha256(old).digest() != old_hash:
                    raise RuntimeError(f"عدم تطابق المصدر عند 0x{off:X}")
                fo.seek(off)
                fo.write(new)
                if progress:
                    progress(i + 1, hdr["count"], "PATCH")
            fo.flush()
            os.fsync(fo.fileno())

    if out.stat().st_size != hdr["out_size"]:
        try:
            out.unlink()
        except OSError:
            pass
        raise RuntimeError("تغير حجم ISO بعد التطبيق؛ تم حذف الناتج.")

    if log:
        log("[4/4] فحص SHA256 للناتج النهائي...")
    got = sha256_file(out, progress, "OUTPUT_SHA")
    if got != hdr["out_sha"]:
        try:
            out.unlink()
        except OSError:
            pass
        raise RuntimeError(
            "فشل فحص SHA256 النهائي؛ تم حذف الناتج.\n"
            f"الحالي: {got.hex()}\nالمطلوب: {hdr['out_sha'].hex()}"
        )
    return got.hex()


def open_folder(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("940x690")
        self.minsize(820, 610)
        self.q = queue.Queue()
        self.busy = False
        self.verified_iso: Path | None = None
        self.info = json.loads(PATCH_INFO.read_text(encoding="utf-8"))
        self.hdr = read_patch_header(PATCH)
        self._build_ui()
        self.after(100, self._poll)
        self.after(250, self._startup_check)

    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista" if sys.platform.startswith("win") else "clam")
        except Exception:
            pass

        top = ttk.Frame(self, padding=14)
        top.pack(fill="x")
        ttk.Label(top, text="DQ8 Arabic PC Patch Studio v46", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(
            top,
            text="يبني ISO عربي جديد من نسخة Dragon Quest VIII USA الأصلية بدون تعديل ملفك الأصلي. "
                 "الباتش Fixed-byte ويشمل النصوص والخط وواجهة UI وإصلاحات v46.",
            wraplength=880,
        ).pack(anchor="w", pady=(5, 0))

        stats = ttk.LabelFrame(self, text="معلومات النسخة", padding=10)
        stats.pack(fill="x", padx=14, pady=(0, 10))
        s = (
            f"Source SHA256: {self.hdr['src_sha'].hex()}\n"
            f"Output SHA256: {self.hdr['out_sha'].hex()}\n"
            f"ISO size: {self.hdr['src_size']:,} bytes    |    Patch records: {self.hdr['count']:,}"
        )
        ttk.Label(stats, text=s, font=("Consolas", 9)).pack(anchor="w")

        io = ttk.LabelFrame(self, text="ISO", padding=10)
        io.pack(fill="x", padx=14, pady=(0, 10))
        self.iso_var = tk.StringVar()
        self.out_var = tk.StringVar()
        row = ttk.Frame(io); row.pack(fill="x", pady=3)
        ttk.Label(row, text="ISO الأصلي", width=14).pack(side="left")
        ttk.Entry(row, textvariable=self.iso_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="اختيار...", command=self.choose_iso).pack(side="left")
        row = ttk.Frame(io); row.pack(fill="x", pady=3)
        ttk.Label(row, text="ISO الناتج", width=14).pack(side="left")
        ttk.Entry(row, textvariable=self.out_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="اختيار...", command=self.choose_out).pack(side="left")

        actions = ttk.Frame(self, padding=(14, 0))
        actions.pack(fill="x")
        self.verify_btn = ttk.Button(actions, text="فحص ISO الأصلي", command=self.verify_clicked)
        self.verify_btn.pack(side="left", padx=(0, 6))
        self.build_btn = ttk.Button(actions, text="بناء ISO عربي v46", command=self.build_clicked, state="disabled")
        self.build_btn.pack(side="left", padx=6)
        ttk.Button(actions, text="فتح ملفات النصوص", command=lambda: open_folder(ROOT / "assets" / "text")).pack(side="right", padx=4)
        ttk.Button(actions, text="فتح Assets", command=lambda: open_folder(ROOT / "assets")).pack(side="right", padx=4)

        prog = ttk.Frame(self, padding=(14, 10, 14, 4)); prog.pack(fill="x")
        self.progress = ttk.Progressbar(prog, maximum=100)
        self.progress.pack(fill="x")
        self.status = tk.StringVar(value="جاهز")
        ttk.Label(prog, textvariable=self.status).pack(anchor="w", pady=(4, 0))

        lf = ttk.LabelFrame(self, text="السجل", padding=6)
        lf.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.log = tk.Text(lf, wrap="word", height=16, font=("Consolas", 9))
        self.log.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.log.yview)
        sb.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=sb.set)

    def _startup_check(self):
        try:
            errs = verify_assets()
            if errs:
                self._log("[WARN] فشل فحص بعض ملفات Assets:\n  " + "\n  ".join(errs))
            else:
                self._log("[PASS] ملفات النصوص والخط وUI وTBL موجودة وبصماتها صحيحة.")
            self._log(f"[PASS] ملف الباتش: {self.hdr['count']:,} كتلة Fixed-byte.")
        except Exception as e:
            self._log("[ERROR] " + str(e))

    def _log(self, text):
        self.log.insert("end", str(text) + "\n")
        self.log.see("end")

    def choose_iso(self):
        p = filedialog.askopenfilename(title="اختر ISO الأصلي", filetypes=[("ISO", "*.iso"), ("All files", "*.*")])
        if p:
            self.iso_var.set(p)
            src = Path(p)
            self.out_var.set(str(src.with_name(src.stem + "_AR_v46.iso")))
            self.verified_iso = None
            self.build_btn.configure(state="disabled")

    def choose_out(self):
        p = filedialog.asksaveasfilename(title="اختر مكان ISO الناتج", defaultextension=".iso", filetypes=[("ISO", "*.iso")])
        if p:
            self.out_var.set(p)

    def _set_busy(self, busy: bool):
        self.busy = busy
        self.verify_btn.configure(state="disabled" if busy else "normal")
        if busy:
            self.build_btn.configure(state="disabled")
        elif self.verified_iso and self.iso_var.get().strip() == str(self.verified_iso):
            self.build_btn.configure(state="normal")

    def _progress_cb(self, done, total, stage):
        if total <= 0:
            pct = 0
        else:
            raw = done / total
            ranges = {
                "SOURCE_SHA": (0, 25),
                "COPY": (25, 45),
                "PATCH": (45, 75),
                "OUTPUT_SHA": (75, 100),
            }
            a, b = ranges.get(stage, (0, 100))
            pct = a + (b - a) * raw
        self.q.put(("progress", (pct, stage)))

    def verify_clicked(self):
        if self.busy:
            return
        src = Path(self.iso_var.get().strip().strip('"'))
        if not src.is_file():
            messagebox.showerror(APP_TITLE, "اختر ملف ISO الأصلي أولًا.")
            return
        self._set_busy(True)
        self.progress["value"] = 0
        self.status.set("جاري فحص ISO...")
        self._log("[1/1] فحص حجم وبصمة ISO الأصلي...")
        threading.Thread(target=self._verify_worker, args=(src,), daemon=True).start()

    def _verify_worker(self, src):
        try:
            verify_source_iso(src, self._progress_cb)
            self.q.put(("verified", src))
        except Exception as e:
            self.q.put(("error", str(e)))
        finally:
            self.q.put(("busy", False))

    def build_clicked(self):
        if self.busy:
            return
        src = Path(self.iso_var.get().strip().strip('"'))
        out = Path(self.out_var.get().strip().strip('"'))
        if not src.is_file():
            messagebox.showerror(APP_TITLE, "ISO الأصلي غير موجود.")
            return
        if not self.out_var.get().strip():
            messagebox.showerror(APP_TITLE, "حدد مكان ISO الناتج.")
            return
        if out.exists() and not messagebox.askyesno(APP_TITLE, "ملف الناتج موجود. هل تريد استبداله؟"):
            return
        self._set_busy(True)
        self.progress["value"] = 0
        self.status.set("جاري بناء ISO العربي...")
        self._log("[1/4] فحص ISO الأصلي...")
        threading.Thread(target=self._build_worker, args=(src, out), daemon=True).start()

    def _build_worker(self, src, out):
        try:
            got = apply_patch(src, out, self._progress_cb, lambda s: self.q.put(("log", s)))
            self.q.put(("done", (out, got)))
        except Exception as e:
            try:
                if out.exists() and out.stat().st_size != self.hdr["out_size"]:
                    out.unlink()
            except Exception:
                pass
            self.q.put(("error", str(e)))
        finally:
            self.q.put(("busy", False))

    def _poll(self):
        try:
            while True:
                typ, val = self.q.get_nowait()
                if typ == "progress":
                    pct, stage = val
                    self.progress["value"] = pct
                    labels = {
                        "SOURCE_SHA": "فحص ISO الأصلي",
                        "COPY": "نسخ ISO",
                        "PATCH": "حقن النصوص والخط وUI",
                        "OUTPUT_SHA": "التحقق النهائي",
                    }
                    self.status.set(f"{labels.get(stage, stage)} — {pct:.1f}%")
                elif typ == "log":
                    self._log(val)
                elif typ == "verified":
                    self.verified_iso = val
                    self.progress["value"] = 100
                    self.status.set("PASS — ISO الأصلي صحيح وجاهز")
                    self._log("[PASS] ISO مطابق للنسخة USA Retail النظيفة.")
                    self.build_btn.configure(state="normal")
                    messagebox.showinfo(APP_TITLE, "ISO الأصلي صحيح. يمكنك الآن بناء النسخة العربية.")
                elif typ == "done":
                    out, got = val
                    self.progress["value"] = 100
                    self.status.set("PASS — اكتمل بناء ISO العربي")
                    self._log(f"[PASS] Output: {out}")
                    self._log(f"[PASS] SHA256: {got}")
                    messagebox.showinfo(APP_TITLE, f"تم بناء ISO بنجاح:\n\n{out}\n\nSHA256:\n{got}")
                elif typ == "error":
                    self.status.set("فشل")
                    self._log("[FAILED] " + val)
                    messagebox.showerror(APP_TITLE, val)
                elif typ == "busy":
                    self._set_busy(val)
        except queue.Empty:
            pass
        self.after(100, self._poll)


def cli():
    import argparse
    ap = argparse.ArgumentParser(description=APP_TITLE)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--apply", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    if a.self_test:
        errs = verify_assets()
        hdr = read_patch_header(PATCH)
        print("ASSETS:", "PASS" if not errs else "FAIL")
        for e in errs:
            print(" -", e)
        print("PATCH RECORDS:", hdr["count"])
        print("SOURCE SHA256:", hdr["src_sha"].hex())
        print("OUTPUT SHA256:", hdr["out_sha"].hex())
        return 0 if not errs else 1
    if a.apply:
        src = a.apply
        out = a.out or src.with_name(src.stem + "_AR_v46.iso")
        print("Applying to:", src)
        got = apply_patch(src, out, lambda d,t,s: print(f"\r{s}: {d*100//max(t,1):3d}%", end="", flush=True), print)
        print("\nPASS", out, got)
        return 0
    App().mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
