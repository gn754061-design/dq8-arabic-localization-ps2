<p align="center">
  <img src="docs/banner.jpg" alt="Dragon Quest VIII Arabic Localization Patch Banner" width="100%" />
</p>

<h1 align="center">Dragon Quest VIII — Arabic Localization Patch (PS2 • v46)</h1>
<h3 align="center">مشروع تعريب لعبة Dragon Quest VIII: Journey of the Cursed King (نسخة PS2 الأمريكية)</h3>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-PlayStation%202-003791?style=for-the-badge&logo=playstation&logoColor=white" alt="Platform PS2" />
  <img src="https://img.shields.io/badge/Title%20ID-SLUS--21207%20(USA)-1f6feb?style=for-the-badge" alt="SLUS-21207" />
  <img src="https://img.shields.io/badge/Version-v46%20FixedByte-d4a017?style=for-the-badge" alt="Version v46" />
  <img src="https://img.shields.io/badge/Strings-30%2C308%20Rows-2ea043?style=for-the-badge" alt="30,308 Strings" />
  <img src="https://img.shields.io/badge/Python-3.10%2B%20(Stdlib%20Only)-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/License-MIT-6e7681?style=for-the-badge" alt="MIT License" />
</p>

---

## نظرة عامة | Overview

حزمة تعريب كاملة لنسخة **PlayStation 2 الأمريكية (`SLUS-21207`)** من لعبة **Dragon Quest VIII: Journey of the Cursed King**، تعتمد على نظام حقن **Fixed-Byte (`DQ8FBP1`)** آمن ومُتحقَّق منه بالبصمة الرقمية (`SHA-256`) للحفاظ على استقرار اللعبة 100% دون تغيير حجم القرص.

A complete Arabic fan-translation patch and open-source toolchain for **Dragon Quest VIII: Journey of the Cursed King (PS2 USA — `SLUS-21207`)**. Built on a deterministic, SHA-256-verified **Fixed-Byte (`DQ8FBP1`)** patching architecture with custom Arabic bitmap fonts, reshaped RTL encoding, unified terminology, and a full patch Builder for future community improvements.

---

## المميزات | Key Features

- **تعريب شامل (`30,308` سطر):** يشمل الحوارات، القوائم، واجهة المستخدم، أسماء الوحوش، الأسلحة، الأدوات، المتاجر، وسجل المعارك.
- **خطوط عربية مخصّصة (`TM2`) وواجهة مترجمة:** خط صغير وكبير مصمّمان خصيصاً لمحرك اللعبة مع جدول ترميز موحّد (`144` محرف عرض عربي).
- **أداة Windows بواجهة رسومية (`GUI`) + سطر أوامر (`CLI`):** تعمل بـ Python القياسي فقط دون الحاجة لأي مكتبات خارجية (`pip`).
- **أداة إعادة بناء رسمية (`BUILD_PATCH.py`):** تتيح تعديل ملفات CSV وإعادة بناء ملف `.dq8p` جديد مع فحص تلقائي لحد البايتات (`allocated_bytes`) وأكواد التحكم (`<MES_...>`) وتوليد البصمات.
- **تحسينات الإصدار `v46`:**
  - توحيد وإصلاح أسماء الأدوات والأسلحة والمعدات (مثل: `سيف المعدن السائل`، `ميدالية`، `خريطة`، `حقيبة`، `مفتاح نهائي`، `قبعة فرح`، `هلاك الزومبي`، `هلاك التنانين`).
  - إصلاح قوائم الواجهة والأخطاء النحوية والتعبيرات الحرفية.
  - تنظيف وتوحيد الأرقام والمحارف المتوافقة مع جدول الخط (`tbl_USER_CORRECT_144.txt`).
  - دمج كتل الباتش في `7,377` كتلة غير متداخلة ومُتحقَّق منها بالكامل.

---

## متطلبات التشغيل والبصمات | Requirements & Verification

> **مهم / Important:** هذا المستودع لا يحتوي على ملف الـ ISO الأصلي للعبة. يجب توفير نسختك القانونية النظيفة من قرص **Dragon Quest VIII (USA) — `SLUS-21207`**.

| البند / Item | القيمة / Value |
| :--- | :--- |
| **اللعبة / Target** | `Dragon Quest VIII - Journey of the Cursed King (USA).iso` (`SLUS-21207`) |
| **حجم القرص / ISO Size** | `4,180,148,224` bytes |
| **بصمة المصدر / Source SHA-256** | `a38f71b7a02f1ae0fe65cc78137ee9c943b75b44473ae1cd5ed89ef0e61400e9` |
| **بصمة الناتج / Output SHA-256 (v46)** | `aea5e7666734ba6577b3695963bc0dcb78db9ad8993f90266920bbfa424adedf` |
| **عدد كتل الباتش / Patch Blocks** | `7,377` non-overlapping fixed-byte blocks |

---

## طريقة التثبيت والتشغيل | How to Patch

### 1. عبر الواجهة الرسومية (Windows GUI)
1. ثبّت **Python 3.10+** مع تفعيل خيار `Add Python to PATH`.
2. شغّل `RUN_WINDOWS.bat`.
3. اختر ملف الـ ISO الأصلي النظيف واضغط **«فحص ISO الأصلي»**.
4. بعد ظهور `PASS`، اضغط **«بناء ISO عربي v46»** (الأداة تنشئ ملفاً جديداً ولا تعدّل ملفك الأصلي).

### 2. عبر سطر الأوامر (CLI)
```bash
# فحص سلامة ملفات المشروع والباتش
python DQ8_PC_PATCH_STUDIO.py --self-test

# تطبيق باتش v46 وبناء ملف الـ ISO العربي
python tools/APPLY_PATCH_CLI.py "Dragon Quest VIII - Journey of the Cursed King (USA).iso" -o "DQ8_USA_AR_v46.iso"
```

---

## للمطورين والمترجمين | Building a Custom Patch

يمكنك تعديل النصوص في `assets/text/DQ8_TEXT_SOURCE_MASTER_v46.csv` ثم إعادة بناء ملف `.dq8p` مباشرة:

```bash
python tools/BUILD_PATCH.py \
  --new-csv assets/text/DQ8_TEXT_SOURCE_MASTER_v46.csv \
  --out-patch patch/DQ8_AR_FIXEDBYTE_v46.dq8p
```

يتحقق الـ Builder تلقائياً من:
- التشكيل العربي الصحيح واتجاه العرض `RTL` وترميز `RAW_TBL_CARRIER` و`NORMAL_TBL_FIXEDBYTE` و`MES_U16_ROW_SLOT`.
- عدم تجاوز `allocated_bytes` لأي سطر (صفر اقتطاع صامت).
- تطابق بصمة كل كتلة أصلية مع الـ ISO النظيف وتحديث `patch/PATCH_INFO.json`.

---

## هيكل المستودع | Repository Structure

```text
├── DQ8_PC_PATCH_STUDIO.py      # أداة Windows الرسومية (GUI + Self-Test)
├── RUN_WINDOWS.bat             # مشغّل سريع للواجهة الرسومية
├── SELF_TEST_WINDOWS.bat       # مشغّل الفحص الذاتي للملفات
├── ASSET_MANIFEST.json         # قائمة بصمات SHA-256 لجميع ملفات المشروع
├── docs/
│   └── banner.jpg              # شعار المستودع
├── patch/
│   ├── DQ8_AR_FIXEDBYTE_v46.dq8p   # باتش v46 النهائي (Fixed-Byte)
│   ├── DQ8_AR_FIXEDBYTE_v45.dq8p   # مرجع v45 السابق
│   ├── PATCH_INFO.json             # بيانات وبصمات الإصدار
│   └── SELF_TEST_RESULT.txt        # نتيجة الاختبار الذاتي
├── tools/
│   ├── APPLY_PATCH_CLI.py          # أداة تطبيق الباتش عبر سطر الأوامر
│   ├── BUILD_PATCH.py              # أداة إعادة بناء ملف .dq8p من CSV
│   ├── dq8_codec.py                # مكتبة التشكيل والترميز (TBL + MES_U16)
│   └── UPGRADE_TRANSLATION_v46.py  # سكربت ترقية وتوحيد نصوص v46
└── assets/
    ├── font/                       # قوالب الخطوط العربية (TM2 PNG)
    ├── tbl/                        # جدول الترميز العربي (144 محرفاً)
    ├── text/                       # ملفات النصوص المصدرية (CSV)
    └── ui/                         # ملفات ومرجعيات الواجهة العربية
```

---

## إخلاء مسؤولية | Legal Notice

هذا مشروع ترجمة مجتمعية غير ربحي. لا يحتوي هذا المستودع على أي ملفات محمية بحقوق النشر من اللعبة الأصلية. جميع حقوق لعبة *Dragon Quest VIII: Journey of the Cursed King* محفوظة لـ **Armor Project / Bird Studio / Level-5 / Square Enix**.
