#!/usr/bin/env python3
"""
DQ8 Arabic PS2 (SLUS-21207) Text Codec & Validator.
Supports:
  - RAW_TBL_CARRIER (1-byte TBL + literal ASCII control tokens)
  - NORMAL_TBL_FIXEDBYTE (1-byte TBL fixed-byte slots)
  - MES_U16_ROW_SLOT (16-bit LE glyph IDs = 1-based TBL line index, 0xFF00=newline, 0xFF02=space, <MES_XXXX>=u16)
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

FORMS: dict[str, tuple[str, str | None, str | None, str | None]] = {
    "ا": ("\uFE8D", "\uFE8E", None, None),
    "أ": ("\uFE83", "\uFE84", None, None),
    "إ": ("\uFE87", "\uFE88", None, None),
    "آ": ("\uFE81", "\uFE82", None, None),
    "ء": ("\uFE80", None, None, None),
    "ؤ": ("\uFE85", "\uFE86", None, None),
    "ئ": ("\uFE89", "\uFE8A", "\uFE8B", "\uFE8C"),
    "ب": ("\uFE8F", "\uFE90", "\uFE91", "\uFE92"),
    "ة": ("\uFE93", "\uFE94", None, None),
    "ت": ("\uFE95", "\uFE96", "\uFE97", "\uFE98"),
    "ث": ("\uFE99", "\uFE9A", "\uFE9B", "\uFE9C"),
    "ج": ("\uFE9D", "\uFE9E", "\uFE9F", "\uFEA0"),
    "ح": ("\uFEA1", "\uFEA2", "\uFEA3", "\uFEA4"),
    "خ": ("\uFEA5", "\uFEA6", "\uFEA7", "\uFEA8"),
    "د": ("\uFEA9", "\uFEAA", None, None),
    "ذ": ("\uFEAB", "\uFEAC", None, None),
    "ر": ("\uFEAD", "\uFEAE", None, None),
    "ز": ("\uFEAF", "\uFEB0", None, None),
    "س": ("\uFEB1", "\uFEB2", "\uFEB3", "\uFEB4"),
    "ش": ("\uFEB5", "\uFEB6", "\uFEB7", "\uFEB8"),
    "ص": ("\uFEB9", "\uFEBA", "\uFEBB", "\uFEBC"),
    "ض": ("\uFEBD", "\uFEBE", "\uFEBF", "\uFEC0"),
    "ط": ("\uFEC1", "\uFEC2", "\uFEC3", "\uFEC4"),
    "ظ": ("\uFEC5", "\uFEC6", "\uFEC7", "\uFEC8"),
    "ع": ("\uFEC9", "\uFECA", "\uFECB", "\uFECC"),
    "غ": ("\uFECD", "\uFECE", "\uFECF", "\uFED0"),
    "ف": ("\uFED1", "\uFED2", "\uFED3", "\uFED4"),
    "ق": ("\uFED5", "\uFED6", "\uFED7", "\uFED8"),
    "ك": ("\uFED9", "\uFEDA", "\uFEDB", "\uFEDC"),
    "ل": ("\uFEDD", "\uFEDE", "\uFEDF", "\uFEE0"),
    "م": ("\uFEE1", "\uFEE2", "\uFEE3", "\uFEE4"),
    "ن": ("\uFEE5", "\uFEE6", "\uFEE7", "\uFEE8"),
    "ه": ("\uFEE9", "\uFEEA", "\uFEEB", "\uFEEC"),
    "و": ("\uFEED", "\uFEEE", None, None),
    "ى": ("\uFEEF", "\uFEF0", None, None),
    "ي": ("\uFEF1", "\uFEF2", "\uFEF3", "\uFEF4"),
}

LAM_ALEF: dict[str, tuple[str, str]] = {
    "ا": ("\uFEFB", "\uFEFC"),
    "أ": ("\uFEF7", "\uFEF8"),
    "إ": ("\uFEF9", "\uFEFA"),
    "آ": ("\uFEF5", "\uFEF6"),
}

EASTERN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
STRIP_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
BRACKET_MIRROR = str.maketrans("()[]{}", ")(][}{")

# Tokens preserved literally in RAW_TBL_CARRIER lines
RAW_TOKEN_RE = re.compile(r"(<[^>]+>|%[0-9]*[a-zA-Z]|\r\n|\n|\\n)")
MES_TOKEN_RE = re.compile(r"(<MES_[0-9A-Fa-f]{4}>|\r\n|\n)")


class DQ8Codec:
    def __init__(self, tbl_path: Path):
        self.char_to_byte: dict[str, int] = {" ": 0x20}
        self.byte_to_char: dict[int, str] = {0x20: " "}
        self.char_to_mes: dict[str, int] = {" ": 0xFF02}
        self.mes_to_char: dict[int, str] = {0xFF02: " "}

        lines = tbl_path.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines, start=1):
            if len(line) < 3 or line[1] != "=":
                continue
            k, v = line[0], line[2:]
            if v == "لإ":
                v = "\uFEF9"
            if k == "Ő":
                b = 0xD5
            elif k == "ő":
                b = 0xF5
            else:
                b = k.encode("cp1252")[0]
            self.char_to_byte[v] = b
            self.byte_to_char[b] = v
            self.char_to_mes[v] = idx
            self.mes_to_char[idx] = v

        # Common punctuation aliases
        self.char_to_byte.setdefault(",", self.char_to_byte.get("،", 0x2C))
        self.char_to_byte.setdefault("?", self.char_to_byte.get("؟", 0x3F))
        self.char_to_byte.setdefault("%", self.char_to_byte.get("٪", 0x25))
        self.char_to_mes.setdefault(",", self.char_to_mes.get("،", 11))
        self.char_to_mes.setdefault("?", self.char_to_mes.get("؟", 30))
        self.char_to_mes.setdefault("%", self.char_to_mes.get("٪", 4))

    @staticmethod
    def normalize_arabic(text: str) -> str:
        text = text.translate(EASTERN_DIGITS)
        text = STRIP_DIACRITICS_RE.sub("", text)
        return text

    @classmethod
    def shape_arabic(cls, text: str) -> str:
        text = cls.normalize_arabic(text)
        out: list[str] = []
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if ch not in FORMS:
                out.append(ch)
                i += 1
                continue
            pj = i > 0 and text[i - 1] in FORMS and FORMS[text[i - 1]][2] is not None
            if ch == "ل" and i + 1 < n and text[i + 1] in LAM_ALEF:
                out.append(LAM_ALEF[text[i + 1]][1 if pj else 0])
                i += 2
                continue
            nj = i + 1 < n and text[i + 1] in FORMS and FORMS[text[i + 1]][1] is not None
            iso, fin, ini, med = FORMS[ch]
            if pj and nj and med:
                out.append(med)
            elif pj and fin:
                out.append(fin)
            elif nj and ini:
                out.append(ini)
            else:
                out.append(iso)
            i += 1
        return "".join(out)

    @classmethod
    def bidi_visual(cls, text: str, mirror_brackets: bool = True) -> str:
        shaped = cls.shape_arabic(text)
        parts = re.split(r"([0-9]+(?:\.[0-9]+)?)", shaped)
        out: list[str] = []
        for p in reversed(parts):
            if not p:
                continue
            if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", p):
                out.append(p)
            else:
                rev = p[::-1]
                if mirror_brackets:
                    rev = rev.translate(BRACKET_MIRROR)
                out.append(rev)
        return "".join(out)

    def encode_raw_run(self, text: str, allow_ascii_fallback: bool = True) -> bytes:
        """Encode a single Arabic/mixed text run (no control tags) to 1-byte TBL."""
        if not text:
            return b""
        # Keep literal speaker prefix "*:" intact at visual end (RTL start)
        prefix_star = False
        if text.startswith("*:"):
            prefix_star = True
            text = text[2:]

        vis = self.bidi_visual(text, mirror_brackets=True)
        out = bytearray()
        for ch in vis:
            b = self.char_to_byte.get(ch)
            if b is not None:
                out.append(b)
            elif allow_ascii_fallback and 0x20 <= ord(ch) <= 0x7E:
                out.append(ord(ch))
            else:
                raise ValueError(f"Unmapped character in RAW_TBL: {ch!r} (U+{ord(ch):04X})")

        if prefix_star:
            out.extend(b":*")
        return bytes(out)

    def encode_raw_slot(self, text: str, allocated_bytes: int, pad_byte: int = 0x00) -> bytes:
        """Encode a RAW_TBL_CARRIER or NORMAL_TBL_FIXEDBYTE string into exact allocated_bytes."""
        out = bytearray()
        tokens = RAW_TOKEN_RE.split(text)
        for tok in tokens:
            if not tok:
                continue
            if RAW_TOKEN_RE.fullmatch(tok):
                if tok == "\r\n":
                    out.extend(b"\r\n")
                elif tok == "\n":
                    out.append(0x0A)
                elif tok == "\\n":
                    out.extend(b"\\n")
                else:
                    out.extend(tok.encode("ascii"))
            else:
                out.extend(self.encode_raw_run(tok))

        if len(out) > allocated_bytes:
            raise ValueError(f"RAW overflow: {len(out)} > {allocated_bytes} bytes for {text!r}")
        if len(out) < allocated_bytes:
            out.extend(bytes([pad_byte]) * (allocated_bytes - len(out)))
        return bytes(out)

    def encode_mes_slot(self, text: str, allocated_bytes: int, pad_u16: int = 0xFF02) -> bytes:
        """Encode a MES_U16_ROW_SLOT string into exact allocated_bytes."""
        if allocated_bytes % 2 != 0:
            raise ValueError(f"MES_U16 allocated_bytes must be even, got {allocated_bytes}")
        max_units = allocated_bytes // 2
        units: list[int] = []

        tokens = MES_TOKEN_RE.split(text)
        for tok in tokens:
            if not tok:
                continue
            if tok in ("\n", "\r\n"):
                units.append(0xFF00)
            elif tok.startswith("<MES_") and tok.endswith(">"):
                val = int(tok[5:9], 16)
                units.append(val)
            else:
                vis = self.bidi_visual(tok, mirror_brackets=True)
                for ch in vis:
                    gid = self.char_to_mes.get(ch)
                    if gid is None:
                        raise ValueError(f"Unmapped character in MES_U16: {ch!r} (U+{ord(ch):04X})")
                    units.append(gid)

        if len(units) > max_units:
            raise ValueError(
                f"MES_U16 overflow: {len(units) * 2} > {allocated_bytes} bytes ({len(units)} > {max_units} units) for {text!r}"
            )
        while len(units) < max_units:
            units.append(pad_u16)
        return struct.pack(f"<{len(units)}H", *units)

    def encode_row(
        self,
        encoding: str,
        text: str,
        allocated_bytes: int,
        existing_slot: bytes | None = None,
    ) -> bytes:
        if encoding == "MES_U16_ROW_SLOT":
            pad_u16 = 0xFF02
            if existing_slot and len(existing_slot) >= 2:
                last_u16 = struct.unpack("<H", existing_slot[-2:])[0]
                if last_u16 in (0x0000, 0xFF02):
                    pad_u16 = last_u16
            return self.encode_mes_slot(text, allocated_bytes, pad_u16=pad_u16)
        elif encoding in ("RAW_TBL_CARRIER", "NORMAL_TBL_FIXEDBYTE"):
            pad_byte = 0x00
            if existing_slot and len(existing_slot) >= 1 and existing_slot[-1] == 0x20:
                pad_byte = 0x20
            return self.encode_raw_slot(text, allocated_bytes, pad_byte=pad_byte)
        else:
            raise ValueError(f"Unsupported encoding: {encoding}")
