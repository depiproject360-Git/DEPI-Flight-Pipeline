## عرض المناقشة المحدث — Azure، 8 ديسمبر 2026

[PowerPoint وPDF وتوزيع الشرائح على الفريق](graduation_azure/README.md). هذا هو تسلسل العرض الحالي؛ الملفات أدناه مراجع تدريبية أقدم.

# ملفات مناقشة مشروع الطيران

أحدث إصدار هو [دليل الفريق v03](../docs/deliverables/v03/README.md)، ويضم
شرح المشروع وشرح الأعضاء الستة مع نتيجة اختبار الحجم في 29 نوفمبر 2026.
الملفات أدناه تحتفظ بشرح v0.2 وتاريخه.

إصدار محدث في 26 نوفمبر 2026. نصوص عربية للتدريب على النسخة الحالية، مع ديمو وأسئلة وأسباب تقنية مقترحة لاختيار المشروع والأدوات. الأسماء والأدوار من صفحة 10 في مستند Flight Project Documents v0.1، وليست إثباتًا لمؤلف كل ملف. على كل عضو تأكيد مساهمته ودوافعه الشخصية قبل استعمال صيغة المتكلم.

## المستند الرئيسي

- [شرح المشروع المحدث v0.2 بصيغة PDF](../docs/deliverables/defense/flight_project_documents_v0_2.pdf)
- [نسخة Word قابلة للتعديل](../docs/deliverables/defense/flight_project_documents_v0_2.docx)
- [المصدر النصي](../docs/flight_project_documents_v0_2.md)
- [مراجعة الجاهزية ونتائج التشغيل](../docs/defense_readiness_20261126.md)
- [دليل تشغيل وتطوير أجهزة الفريق](../docs/team_handbook_ar.md)

## ملف كل عضو

| الترتيب | العضو ودوره في العرض | المصدر | PDF | Word |
|---|---|---|---|---|
| 1 | Ahmed Mosaad — المقدمة وKafka والتكامل | [النص](ahmed_mosaad_script_ar.md) | [PDF](../docs/deliverables/defense/ahmed_mosaad_defense_ar.pdf) | [Word](../docs/deliverables/defense/ahmed_mosaad_defense_ar.docx) |
| 2 | Rawan Wahby — البيانات والعلاقات والجودة | [النص](rawan_wahby_script_ar.md) | [PDF](../docs/deliverables/defense/rawan_wahby_defense_ar.pdf) | [Word](../docs/deliverables/defense/rawan_wahby_defense_ar.docx) |
| 3 | Ahmed Sayed — Spark Batch وStreaming | [النص](ahmed_sayed_script_ar.md) | [PDF](../docs/deliverables/defense/ahmed_sayed_defense_ar.pdf) | [Word](../docs/deliverables/defense/ahmed_sayed_defense_ar.docx) |
| 4 | Engy Abdelwahab — Airflow وتشغيل Talend | [النص](engy_abdelwahab_script_ar.md) | [PDF](../docs/deliverables/defense/engy_abdelwahab_defense_ar.pdf) | [Word](../docs/deliverables/defense/engy_abdelwahab_defense_ar.docx) |
| 5 | Fathy Ebrahim — Power BI وتفسير المقاييس | [النص](fathy_ebrahim_script_ar.md) | [PDF](../docs/deliverables/defense/fathy_ebrahim_defense_ar.pdf) | [Word](../docs/deliverables/defense/fathy_ebrahim_defense_ar.docx) |
| 6 | Ebrahim Nawara — التوثيق والتسليم والخاتمة | [النص](ebrahim_nawara_script_ar.md) | [PDF](../docs/deliverables/defense/ebrahim_nawara_defense_ar.pdf) | [Word](../docs/deliverables/defense/ebrahim_nawara_defense_ar.docx) |

كل brief من صفحتين، ومدة الكلام المقترحة دقيقتان إلى ثلاث مع تعديل الزمن بعد تدريب فعلي. إجمالي العرض نحو 15 إلى 18 دقيقة قبل الأسئلة. اتفقوا على تسليم الكلام بالترتيب أعلاه، وعلى تقسيم Talend بين روان لقواعد البيانات وإنجي للتنفيذ والجدولة.

افتحوا نفس snapshot والتقرير قبل المناقشة. تأكدوا من مسار AnalyticsFolder واحفظوا التقرير. تشغيل DAG كامل قد يستغرق وقتًا مع تراكم ملفات streaming؛ جهزوا run مكتملًا وأظهروا run_id وتاريخه عند استعمال تسجيل سابق. لا توقفوا consumer أوتحذفوا checkpoint أثناء عرض مشترك.

هذه الملفات تستبدل النصوص القديمة التي كانت تصف Star Schema وTalend وPower BI كأجزاء غير متاحة. التقارير التاريخية تحت docs تحتفظ بتاريخها؛ لا تخلطوا نتائجها مع تحقق الجلسة الحالية. إصدار PDF الأصلي محفوظ دون استبدال، وv0.2 هوالمستند الذي يشرح التسليم المحدث.
