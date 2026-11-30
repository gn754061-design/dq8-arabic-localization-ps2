DQ8 Arabic PC Patch Studio v46
================================

هذه الحزمة تجمع ملفات مشروع التعريب للـPC (نسخة Dragon Quest VIII USA — SLUS-21207):

1) assets/text/
   - DQ8_TEXT_SOURCE_MASTER_v46.csv
     ملف النصوص الموحّد والمحدّث (إصلاح 285 سطراً: توحيد أسماء الأدوات والمعدات،
     إصلاح التعريبات الحرفية الركيكة، إصلاح الأخطاء النحوية، وتوحيد الأرقام).
   - DQ8_TEXT_SOURCE_MASTER_v45.csv (المرجع السابق محفوظ بدون تعديل).

2) assets/font/
   - 00_FontTex_s3_europe_Challenge_0.tm2.png
   - 01_FontTex_l3_europe_Challenge_0.tm2.png

3) assets/ui/
   - menu_nml_1_8664_AR_v11.bin
   - menu_labels_reference.png

4) assets/tbl/
   - tbl_USER_CORRECT_144.txt (تم تصحيح P=ﻹ إلى شكل العرض الموحّد U+FEF9).

5) patch/
   - DQ8_AR_FIXEDBYTE_v46.dq8p
     باتش v46 النهائي Fixed-byte (7,378 كتلة مدمجة وغير متداخلة، مختبرة بالـSHA256).
   - DQ8_AR_FIXEDBYTE_v45.dq8p (محفوظ كمرجع).
   - PATCH_INFO.json / SELF_TEST_RESULT.txt

6) tools/
   - APPLY_PATCH_CLI.py (تم إصلاح مسار الباتش ودعم خيار --patch).
   - dq8_codec.py (مُرمِّز النصوص العربية لـ RAW_TBL و NORMAL_TBL و MES_U16).
   - BUILD_PATCH.py (أداة Builder رسمية لإعادة بناء .dq8p من أي تعديل مستقبلي على CSV).
   - UPGRADE_TRANSLATION_v46.py (سكربت توثيق وتطبيق ترقيات v46).

7) DQ8_PC_PATCH_STUDIO.py + RUN_WINDOWS.bat
   أداة Windows بواجهة رسومية (Python القياسي فقط، بدون مكتبات خارجية).

الاستخدام على Windows
---------------------
- شغّل RUN_WINDOWS.bat.
- اختر ISO الأصلي:
  Dragon Quest VIII - Journey of the Cursed King (USA).iso
- اضغط «فحص ISO الأصلي».
- بعد PASS اضغط «بناء ISO عربي v46».
- الأداة تنشئ ملف ISO جديداً ولا تعدّل الملف الأصلي.

إعادة بناء الباتش بعد تعديل النصوص مستقبلاً
--------------------------------------------
  python tools\BUILD_PATCH.py --new-csv assets\text\DQ8_TEXT_SOURCE_MASTER_v46.csv --out-patch patch\DQ8_AR_FIXEDBYTE_v46.dq8p

النسخة الأصلية المطلوبة
-----------------------
Size: 4,180,148,224 bytes
SHA256: a38f71b7a02f1ae0fe65cc78137ee9c943b75b44473ae1cd5ed89ef0e61400e9

الناتج المتوقع (v46)
--------------------
SHA256: aea5e7666734ba6577b3695963bc0dcb78db9ad8993f90266920bbfa424adedf
