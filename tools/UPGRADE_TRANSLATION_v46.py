#!/usr/bin/env python3
"""
Upgrades DQ8_TEXT_SOURCE_MASTER_v45.csv -> DQ8_TEXT_SOURCE_MASTER_v46.csv.
Fixes:
  1. Phonetic English-to-Arabic item/equipment names (restoring & unifying clean Arabic terminology).
  2. Inconsistent item/weapon/equipment terminology between BASE_TEXT_V38 and V45_NAMES_OVERRIDE.
  3. Arabic grammar typos ('لالصحة' -> 'للصحة', 'لالسحر' -> 'للسحر').
  4. UI/menu phonetic garbage ('ون/وفف', 'بلايير/وفف', 'الحالة يففيكتس', 'ماجيك ديفينكي', etc.).
  5. Untranslated UI strings ('\\n Quit' -> '\\n خروج') and unmapped '×' character.
  6. Eastern Arabic digits ('٠-٩' -> '0-9') and diacritics/tatweel normalization.
All changes are verified against allocated_bytes and the 144-char TBL by BUILD_PATCH.py.
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

from dq8_codec import DQ8Codec

EASTERN_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
STRIP_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")

# Exact English (lowercased) -> clean unified Arabic name (checked to fit allocated_bytes!)
ITEM_GLOSSARY: dict[str, str] = {
    # Phonetic garbage fixes (V45_NAMES_OVERRIDE & BASE)
    "bastard sword": "سيف باستارد",
    "bastard swords": "سيف باستارد",
    "liquid metal sword": "سيف المعدن السائل",
    "liquid metal swords": "سيف المعدن السائل",
    "zombiesbane": "هلاك الزومبي",
    "zombiesbanes": "هلاك الزومبي",
    "dragonsbane": "هلاك تنانين",
    "dragonsbanes": "هلاك التنانين",
    "bardiche of binding": "بلطة التقييد",
    "bardiches of binding": "بلطات التقييد",
    "happy hat": "قبعة فرح",
    "happy hats": "قبعات فرح",
    "king axe": "فأس ملك",
    "king axes": "فؤوس ملك",
    "moon axe": "فأس قمر",
    "moon axes": "فؤوس قمر",
    "mini medal": "ميدالية",
    "mini medals": "ميداليات",
    "silk robe": "رداء حرير",
    "silk robes": "أردية حرير",
    "skull ring": "خاتم جمجمة",
    "skull rings": "خواتم جمجمة",
    "tool bag": "حقيبة",
    "tool bags": "حقائب",
    "velvet cape": "عباءة مخمل",
    "velvet capes": "عباءة مخمل",
    "world map": "خريطة",
    "world maps": "خرائط عالم",
    "dummy bag": "كيس وهمي",
    "dummy bags": "كيس وهمي",
    "dummy cap": "قبعة وهم",
    "dummy caps": "قبعة وهمية",
    "dummy card": "بطاقة وهم",
    "dummy staff": "عصا وهمية",
    "dummy hammer": "مطرقة وهمية",
    # Terminology unifications (consistent across menus, shops, battle, dialogue)
    "steel broadsword": "سيف فولاذي عريض",
    "rusty old sword": "سيف قديم صدئ",
    "dragovian king sword": "سيف ملك الدراغوفيين",
    "<:u>ber falcon blade": "نصل الصقر الخارق",
    "<:u>ber miracle sword": "سيف المعجزة الخارق",
    "<:u>ber war hammer": "مطرقة حرب خارقة",
    "<:u>ber double-edge": "ذو الحدين الخارق",
    "hermes' hat": "قبعة هيرميس",
    "antidotal herb": "عشبة ترياق",
    "assassin's dagger": "خنجر القاتل",
    "icicle dirk": "خنجر الجليد",
    "wizard's staff": "عصا الساحر",
    "bronze helmet": "خوذة برونزية",
    "bronze knife": "سكين برونزية",
    "battle fork": "شوكة القتال",
    "godbird's soulstone": "حجر روح الطائر",
    "godbird sceptre": "صولجان الطائر",
    "staff of divine wrath": "عصا الغضب الإلهي",
    "bandit axe": "فأس اللصوص",
    "bandit mail": "درع اللصوص",
    "poison needle": "إبرة السم",
    "demon spear": "رمح الشيطان",
    "metal king spear": "رمح ملك المعادن",
    "super spicy cheese": "جبن شديد الحرارة",
    "c-c-cold cheese": "جبن شديد التجمد",
    "chunky cheese": "جبن متكتل",
    "ultimate key": "مفتاح نهائي",
    "ultimate keys": "مفاتيح نهائية",
}

# Specific source_id overrides for UI/menu phonetic garbage & unmapped chars
SOURCE_ID_OVERRIDES: dict[str, str] = {
    "DATA:147:-:3963:3991": "صحة الفريق ضعف\r\nقوة السلايم!",
    "DATA:8633:3:MESMSG:376:1523": (
        "تعظيم القوة\nتغيير المستويات\nعلاج الكل\nتأثيرات الحالة\n"
        "ملء الأدوات\nتعديل الذهب\nتغيير الخصائص\nتغيير المهارات\nتحديد أداة"
    ),
    "DATA:8633:3:MESMSG:394:9C5F": (
        "الدفاع: <MES_FBFA>\nآر1 زود 10 آر2 نقص 10\n"
        "يسار زود 1 يمين نقص 1\nدائرة: تأكيد"
    ),
    "DATA:8633:3:MESMSG:406:9C68": "نعم\nلا",
    "DATA:8633:3:MESMSG:409:9C6A": "اللاعب\nوحش\nإيقاف",
    "DATA:8633:3:MESMSG:442:9C96": (
        "دفاع السحر\nفريز: <MES_FBFA>\nسيز: <MES_FBF9>\nبانغ: <MES_FBF8>\n"
        "ووش: <MES_FBF7>\nزاب: <MES_FBF6>\nكراك: <MES_FBF5>\nإعماء: <MES_FBF4>\n"
        "نوم: <MES_FBF3>\nفتك: <MES_FBE6>\nامتصاص سحر: <MES_FBE5>\n"
        "كتم: <MES_FBE4>\nارتباك: <MES_FBE3>\nإضعاف: <MES_FBE2>"
    ),
    "DATA:8633:3:MESMSG:443:9C9B": (
        "إبطاء: <MES_FBFA>\nسم: <MES_FBF9>\nراحة دور: <MES_FBF8>\n"
        "ختم الرقص: <MES_FBF7>\nلهيب: <MES_FBF6>\nعاصفة ثلج: <MES_FBF5>\n"
        "ضربة: <MES_FBF4>\nشلل: <MES_FBF3>\nغونتاي: <MES_FBE6>\n"
        "موشاسو: <MES_FBE5>\nتركيز: <MES_FBE4>\nترهيب: <MES_FBE3>\nالكل: <MES_FBE2>"
    ),
    "DATA:8633:6:1455:1462": "\\n خروج",
}


def fits_slot(codec: DQ8Codec, enc: str, text: str, ab: int) -> bool:
    try:
        codec.encode_row(enc, text, ab)
        return True
    except Exception:
        return False


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(__file__).resolve().parent.parent
    in_csv = root / "assets" / "text" / "DQ8_TEXT_SOURCE_MASTER_v45.csv"
    out_csv = root / "assets" / "text" / "DQ8_TEXT_SOURCE_MASTER_v46.csv"
    codec = DQ8Codec(root / "assets" / "tbl" / "tbl_USER_CORRECT_144.txt")

    with in_csv.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    counts = Counter()
    skipped_fit = []

    for r in rows:
        if r["inject"].lower() != "yes":
            continue
        ab = int(r["allocated_bytes"])
        enc = r["encoding"]
        sid = r["source_id"]
        en_l = r["english_original"].strip().lower()
        orig_ar = r["arabic_final"]
        new_ar = orig_ar

        # 1. Exact source_id overrides (UI/menu garbage, unmapped ×, untranslated Quit)
        if sid in SOURCE_ID_OVERRIDES:
            cand = SOURCE_ID_OVERRIDES[sid]
            if fits_slot(codec, enc, cand, ab):
                new_ar = cand
                counts["source_id_override"] += 1
            else:
                skipped_fit.append((sid, ab, cand))

        # 2. Item & equipment glossary unification (only for item/dialogue/message/binary/monster_name short slots)
        elif en_l in ITEM_GLOSSARY and r["category"] in (
            "item", "dialogue", "message", "binary_candidate", "ui_system"
        ):
            cand = ITEM_GLOSSARY[en_l]
            if cand != new_ar:
                if fits_slot(codec, enc, cand, ab):
                    new_ar = cand
                    counts["glossary_unified"] += 1
                else:
                    skipped_fit.append((sid, ab, cand))

        # 3. Grammar & literal idiom fixes
        if "لالصحة" in new_ar or "لالسحر" in new_ar or "قطعة كيك" in new_ar:
            cand = (
                new_ar.replace("لالصحة", "للصحة")
                .replace("لالسحر", "للسحر")
                .replace("قطعة كيك", "سهلة جدا")
            )
            if fits_slot(codec, enc, cand, ab):
                new_ar = cand
                counts["grammar_idiom_fixed"] += 1

        # 4. Normalize Eastern Arabic digits (٠-٩ -> 0-9) and strip diacritics/tatweel
        norm = STRIP_DIACRITICS_RE.sub("", new_ar.translate(EASTERN_DIGITS))
        if norm != new_ar:
            if fits_slot(codec, enc, norm, ab):
                new_ar = norm
                counts["digits_diacritics_cleaned"] += 1

        if new_ar != orig_ar:
            r["arabic_final"] = new_ar
            note = r.get("notes", "")
            r["notes"] = (note + "; v46_qa_fix").lstrip("; ")
            counts["total_rows_modified"] += 1

    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {out_csv}")
    for k, v in sorted(counts.items()):
        print(f"  {k}: {v}")
    if skipped_fit:
        print(f"Skipped due to slot limit ({len(skipped_fit)}):")
        for x in skipped_fit[:10]:
            print(" ", x)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
