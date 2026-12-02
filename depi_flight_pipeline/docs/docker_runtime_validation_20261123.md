# تشغيل مشروع الرحلات والتحقق منه

تاريخ التنفيذ: 23 نوفمبر 2026. النطاق الذي تم تشغيله هو مسار Batch المحلي من CSV إلى HDFS ثم Spark وHive تحت جدولة Airflow. هذا إثبات تشغيل لهذا المسار، ولا يثبت اكتمال التصميم الأوسع في مستند المشروع.

أضيف Kafka وStreaming لاحقًا في نفس اليوم. هذا التقرير يحتفظ بنتيجة مرحلة Batch؛ التهيئة الحالية ونتيجة اختبار المسار المتكامل موثقتان في [دليل Kafka وStreaming](kafka_streaming.md).

## البيئة

Docker Desktop 4.99.0 وDocker Engine 29.9.3 وCompose v5.7.0 مع Linux containers وWSL 2 كانت مثبتة بالفعل. تم تنزيل صور المشروع وبناء الصورة المحلية `depi-airflow-spark:local` وفيها Airflow 2.9.1 وPython 3.12 وJava 17 وPySpark 3.5.1 وSpark Provider 5.0.0. خدمات Spark تستخدم صورة Apache Spark 3.5.1، وHive Metastore يستخدم Hive 3.1.3، وPostgreSQL يستخدم الإصدار 14.

تم تثبيت مكتبات التشغيل داخل الحاويات؛ لا يحتاج تشغيل Batch إلى تثبيت Airflow على Windows أوتعديل بيئة Python المشتركة بالمستودع.

## الإصلاحات

- تثبيت نسخة Airflow أثناء إضافة الحزم، مع `pip check` عند بناء الصورة.
- تجهيز ملكية مجلد metadata لـHive وتهيئة schema فقط عند غيابها، مع اختبار إعادة تشغيل Metastore بنجاح.
- نسخ مكتبات Hive وHadoop من صورة Hive إلى volume يقرأه Airflow، واستخدام وضع `path` في Spark بدل تنزيل Maven أثناء المهمة. هذا وضع يدعمه [توثيق Spark 3.5.1](https://downloads.apache.org/spark/docs/3.5.1/configuration.html).
- استخدام شبكة `depi-flight-pipeline-network`؛ اسم الشبكة الافتراضي المحتوي على underscore تسبب في رفض URI بعد تحويل عنوان Metastore إلى canonical hostname.
- تحديد عنوان driver على `airflow-scheduler` ليستطيع Spark Worker الاتصال به.
- إنشاء warehouse وتعيين مالكه إلى `airflow` بدل منحه كتابة عامة، وإيقاف سكريبت الرفع عند فشل أوامر Docker.
- إضافة سكريبت Windows لبدء الخدمات وانتظار DataNode ورفع العينات، وفحص مستقل لقراءة الجداول، وضبط ملفات Bash لتبقى بنهايات LF.

## نتائج التحقق

| الفحص | النتيجة |
|---|---|
| بناء صورة Airflow وفحص الاعتماديات | نجح، و`pip check` لم يجد تعارضات؛ أعيد الفحص داخل الحاوية الشغالة بنجاح |
| Compose وPython وPowerShell وBash | تحقق صياغة ناجح للملفات المضافة والمعدلة، مع فحص روابط README و`git diff --check` |
| HDFS | DataNode حي، والملفات الستة موجودة؛ لا missing أوcorrupt blocks في فحص البداية |
| Airflow | لا أخطاء استيراد DAGs؛ قاعدة metadata والـScheduler بحالة healthy |
| `setup_validation_20261123` | نجح في المحاولة الثانية بعد إصلاح اسم الشبكة، وأنشأ الجداول الستة |
| قراءة مستقلة من Hive | تحقق `validate_hive_tables.py` من أسماء الأعمدة ومن أربعة صفوف لكل جدول |
| `setup_repeat_validation_20261123` | نجح في أول محاولة، وأعاد تحميل أربعة صفوف لكل جدول دون مضاعفة |
| سكريبت بدء المشروع على Windows | نجح بكود خروج 0 في البناء من الكاش وبدء الخدمات وانتظار DataNode ورفع CSV |
| قراءة Hive بعد إعادة التحميل وإعادة إنشاء حاويات Airflow | نجحت مجددًا؛ الجداول الستة محفوظة وكل جدول فيه أربعة صفوف |
| واجهات 8080 و8081 و8082 و9870 | استجابت جميعها بكود HTTP 200 |

الجداول هي `flight_data.airport` و`flight_data.date` و`flight_data.flight` و`flight_data.passenger` و`flight_data.ticket` و`flight_data.weather`. هذه 24 صفًا موزعة على ستة جداول؛ ليست 24 حجزًا.

محاولة الجدولة الأولى التي كانت تنتظر Maven أوقفت أثناء تعديل طريقة تحميل المكتبات وسجلت كفاشلة. تبقى سجلاتها وسجل محاولة اسم الشبكة ظاهرة للتشخيص؛ لا تعني أن التشغيلات النهائية فشلت.

سجلات البناء وقراءة Hive وبدء الخدمات موجودة محليًا تحت `logs/flight_*.log`، وسجلات المهام تحت `depi_flight_pipeline/airflow/logs/`. هذه مخرجات محلية مستبعدة من Git.

## التشغيل بعد الريستارت

ابدأ Docker Desktop وانتظر جاهزية Linux engine. من جذر المستودع نفذ:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_flight_pipeline.ps1
```

افتح [Airflow](http://localhost:8080) بالمستخدم `airflow` وكلمة المرور `airflow`، ثم شغل `hdfs_to_hive_batch_pipeline` عند الحاجة. الـDAG مفعّل بجدولة يومية. خطوات القراءة المستقلة موجودة في [README](../README.md).

التخزين محفوظ في Docker named volumes. أمر `docker compose down` يوقف المشروع ويحافظ عليها؛ خيار `-v` يحذفها. المشروع للاستخدام المحلي والتدريب.

## المساحة وحدود النطاق

أثناء التنزيل نقصت مساحة C. بعد موافقة المستخدم حذفت أقدم 11 أرشيف workspace من أكتوبر 2026 داخل `.local-backups`، بعد اختبار سلامة أرشيف 23 نوفمبر؛ بقيت نسخ نوفمبر ونسخة `full_workspace` محفوظة. وفر ذلك حوالي 2.9 GiB.

Kafka producer وStreaming receiver يظلان مثالين منفصلين غير مشغلين بواسطة هذا Compose. لم تضف هذه المهمة Talend أوPower BI أوWeather API أوFACT_BOOKING؛ تلك فجوات تنفيذ سبق توثيقها في [المراجعة](project_review_ar.md). كما أن نجاح العينات لا يثبت جاهزية بيانات إنتاجية أوأحجام ملايين السجلات.
