# دليل الفريق: تجهّز وتشغّل وتعدّل وتسلّم إزاي؟

نسخة شرح بالعامية المصرية — v03 — 29 نوفمبر 2026

[فهرس الحزمة](README.md) · [الدليل الأصلي](../team_handbook_ar.md)

## 1. اختار طريقك قبل ما تنزّل برامج

لو هدفك تعرض النسخة الجاهزة، استخدم الحزمة المحمولة اللي الفريق جهزها. لو هتعدل الكود وتعمل مساهمة، اشتغل من Git. الاتنين مش نفس الحاجة: الحزمة ممكن يبقى فيها صور Docker وبيانات متخزنة، أما clone جديد مفيهوش البيانات والـvolumes ولا تثبيت Talend.

المشروع المقصود هنا فولدر `depi_flight_pipeline`. المشاريع والتمارين التانية اللي في نفس المستودع مستقلة. [فكرة المشروع](flight_project_documents_v03_eg.md) هتديك الصورة قبل التشغيل.

## 2. محتاج إيه على جهازك؟

| احتياجك | البرامج |
|---|---|
| تشغيل المنظومة المحلية | Windows مناسب لـDocker، وWSL 2، وDocker Desktop بنظام Linux containers، ومتصفح |
| تعديل المصدر | Git وVS Code، وPython 3.12 للاختبارات والأدوات المحلية |
| فتح وتعديل التقرير | Power BI Desktop يدعم PBIP/TMDL/PBIR |
| تعديل وإعادة تصدير Job | Talend Studio موجود ومتوافق، وJDK مناسب للنسخة |

مش محتاج Node.js للواجهة الحالية؛ هي HTML/CSS/JavaScript من غير npm build. ومش محتاج تثبّت Airflow أوSpark أوHadoop على Windows؛ دول في الحاويات.

ذاكرة 16GB أو أكتر أنسب للتجربة، مع حوالي 8GB متاحة لبيئة Docker/WSL ومساحة إضافية للصور والبيانات. ده تقدير للمشروع، مش ضمان أداء. الحزمة الموثقة Linux x86_64؛ تشغيلها على ARM أو جهاز فعلي تاني محتاج تحقق، مش افتراض.

الإصدارات المثبتة في وصف البيئة تشمل Airflow 2.9.1 وSpark/PySpark 3.5.1 وKafka 3.9.1 وHive 3.1.3 وHadoop 3.2.1 وPostgreSQL 14. افتكر إن Java 17 جوه صورة Airflow مختلف عن JDK 11 اللي استخدمناه لفتح Studio محليًا.

## 3. جهّز WSL وDocker

افحص Virtualization في Task Manager → Performance → CPU. لو WSL مش موجود، تجهيزه بيكون حسب صلاحيات الجهاز وتعليمات Microsoft؛ الأوامر اللي في الدليل الأصلي بتشرح الخطوات. ما تغيّرش إعدادات جهاز مُدار من غير ما تكون مسموحة عندك.

للفحص من PowerShell:

```powershell
wsl --status
wsl --list --verbose
docker version
docker compose version
docker info --format '{{.OSType}} {{.Architecture}}'
```

عايز تشوف Docker Client وServer شغالين، والنوع Linux. لو `docker` مش معروف، افتح Terminal جديدة بعد التثبيت؛ مساعدات المشروع كمان بتدور على مكان Docker Desktop الخاص بالمستخدم.

لو احتجت تزود ذاكرة WSL، ادمج الإعداد مع الموجود في `.wslconfig` بدل ما تمسح إعداداتك. تطبيقه ممكن يحتاج إيقاف Docker و`wsl --shutdown`؛ الأمر بيوقف توزيعات WSL التانية كمان، فاحفظ شغلك الأول. مش مطلوب تغيير ذاكرة الجهاز لو البيئة الحالية شغالة كويس.

## 4. تشغيل الحزمة المحمولة

استلم ZIP الكامل من مسؤول التسليم، مش بس فولدر `portable/` من Git. الحجم اللي اتوثق لحزمة أقدم حوالي 3.4GB؛ الحجم ده مش وصف مضمون لأي حزمة جديدة.

1. فك الأرشيف كله في مسار محلي واضح، مثل `C:\DEPI_Flight_Portable`.
2. اقرأ `README_FIRST.html` وشغّل Docker Desktop.
3. استخدم `VERIFY_PACKAGE.cmd` لفحص الحزمة الأصلية قبل تعديلها.
4. شغّل `START_PROJECT.cmd` واستنى READY؛ الاستعادة الأولى ممكن تاخد وقت.
5. استخدم `OPEN_BOOKINGS.cmd` للموقع و`OPEN_POWER_BI.cmd` للتقرير.
6. `REFRESH_ANALYTICS.cmd` لتحديث التحليلات و`STOP_PROJECT.cmd` للإيقاف المعتاد.

أول تشغيل بيستعيد التخزين حسب مشغل الحزمة، وبعد كده بيستعمل بياناتك الحالية. لو ظهر تعارض volumes أوصور أومنافذ، افحصه؛ ما تمسحش البيانات عشان تتجاوز الرسالة. بص على `portable_start.log`.

الحزمة لقطة زمنية. حجوزات جديدة على جهازك مش بتدخل تلقائيًا في ZIP الأصلي، وتعديلات الكود الحالية مش بتعيد بناء حزمة قديمة. قبل ما تسلّمها قول رقم نسختها وإيه اللي فيها وإيه اللي اتجرب عليها.

## 5. تجهيز نسخة تطوير من Git

كل عضو يستخدم حسابه وصلاحياته. اتفقوا على المستودع والفرع المعتمد؛ وجود تغييرات على فرع feature مش معناه إنها وصلت `main` أوGitHub بالفعل. شوف `git status` و`git log -1 --oneline`، وراجع README وCONTRIBUTING قبل التعديل.

من **جذر المستودع**، مش فولدر الطيران:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

اختار المفسر ده في VS Code. مش لازم تعمل Activate؛ استخدام المسار الصريح بيقلل اللخبطة. `requirements-dev.txt` لأدوات تطوير المستودع، مش لتثبيت خدمات المنظومة على Windows.

clone جديد مش بيجيب `.venv` ولاصور Docker ولاvolumes ولاالنواتج المولدة ولاStudio ولاBuild Job بمكتباته. قبل أول DAG لازم تجهّز تصدير Talend أو تستلمه من مصدر الفريق المعروف وتتحقق من نسخته.

## 6. شغّل المشروع من المصدر

الأوامر الجاية من `C:\DEPI\DEPI-Data-Engineering-Project`، أو جذر نسختك المكافئ:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_flight_pipeline.ps1
```

ده مسار البناء والتشغيل الأول. لو الصور موجودة ومفيش تغيير dependencies/Dockerfile، استعمل:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_flight_pipeline.ps1 -SkipBuild
```

`SkipBuild` مش بينزل صورة ناقصة ومش بيثبت مكتبة جديدة. المساعد بيجهز الخدمات ويرفع CSV لـHDFS؛ ده لسه مش إثبات إن التحليلات نجحت.

| الشاشة | العنوان على نفس الجهاز |
|---|---|
| رحّال | `http://localhost:8090` |
| Airflow | `http://localhost:8080` |
| Spark Master | `http://localhost:8081` |
| Spark Worker | `http://localhost:8082` |
| HDFS NameNode | `http://localhost:9870` |

المنافذ منشورة على localhost. كلمة localhost جوه الحاوية تعني الحاوية نفسها؛ أسماء خدمات زي `kafka:9092` و`postgres:5432` للاتصال الداخلي.

## 7. جرّب الموقع وحدّث التحليلات

اختار رحلة وراكب وفئة ودفع تجريبي، واعمل حجز. تابع مؤشر انتظار الإرسال، جرّب البحث والتصفية، وبعدها جرّب إلغاء حجز. إعادة نفس الطلب بنفس المفتاح ما تعملش حجز جديد؛ تغيير الاختيارات يبدأ طلب جديد.

عداد الموقع مختلف عن التقرير: الموقع حجوزات البوابة، والتقرير فيه batch ومولّد Kafka كمان. ما تستخدمش عدم التساوي كدليل عطل من غير ما تراجع نطاق كل رقم.

لتحديث التحليلات من جذر المستودع:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\refresh_flight_analytics.ps1
```

الترتيب: تحميل مراجع Hive → تسجيل الأحداث → جلب الطقس → مرجع Talend → بناء Mart → نشر PostgreSQL. المساعد بينتظر DAG. لو انتظار المساعد انتهى، الـDAG ممكن يكون لسه شغال؛ افحصه قبل تشغيل دورة جديدة.

بعد نجاح الدورة افتح Power BI واضغط Refresh. تحديث صفحة المتصفح مش تحديث التقرير. ما تعملش Refresh أثناء كتابة ملفات Mart؛ الملفات متعددة، ومش كلها بتتبدل في لحظة واحدة.

## 8. تشغيل الحجم الكبير

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\run_big_data.ps1 -Rows 1000000 -Partitions 8
```

ابدأ بـ10000 صف لو موارد الجهاز محدودة. كل تشغيل له RunId جديد. المساعد بينشئ الطبقات ويتحقق من المحفوظ وينشر `scale_powerbi/scale_gold.csv`. شوف خروج التشغيل ودليل PASS وملف Gold، وبعدها Refresh ثم صفحة `Big Data - Synthetic Scale`.

اختبار الحجم مش جزء من الست مهام اليومية. نجاحه مش إثبات Kafka throughput. ما تحذفش تشغيل قديم أوcheckpoint لإخفاء فشل أوتجاوز run ID موجود.

## 9. فتح Talend وتعديل Job

الحالة المحلية الأخيرة: Studio ESB 8.0.1، مشروع `DEPI_FLIGHT_V03`، وJob `flight_reference_etl 0.1`. القالب القابل للاستيراد موجود في `talend/flight_reference_etl_import.zip`.

لو محتاج تجهّز archive من المصدر، من جذر المستودع:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_talend_studio.ps1 -PrepareOnly
```

في Studio افتح مشروعك، وImport Items تحت Job Designs، وبعدها افتح الـJob. من Contexts الخاصة بالـJob اضبط:

```text
reference_dir = C:/DEPI/DEPI-Data-Engineering-Project/depi_flight_pipeline/data
output_dir = C:/DEPI/DEPI-Data-Engineering-Project/depi_flight_pipeline/outputs/studio_validation
```

Run ناجح لازم يرجع exit code 0 وأربع سجلات. افحص الناتج بـ:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/talend/validate_studio_output.py
```

بعد التعديل: Save → Build Job → Standalone Job → Shell launcher All → Context Default. احتفظ بمجلدي job و`lib` مع بعض داخل `outputs/talend_build/` حسب [دليل Talend](../../talend/README.md). خد نسخة من التصدير القديم قبل استبداله.

Airflow بيشغّل التصدير الفعلي بـ`run_talend_reference.sh` ويمرر مسارات Linux. تشغيل Java المستقل لا يحدّث تصدير Studio. وفتح الـJob اللي حصل مؤخرًا مش دليل Run/Build جديد. لو ظهر اتفاق ترخيص، صاحب الجهاز يراجعه ويختار؛ ما تعتبرش فتح المشروع موافقة تلقائية عليه.

## 10. Power BI من غير لخبطة مسارات

افتح `powerbi/FlightAnalytics.pbip` مع وجود مجلدي Report وSemanticModel جنبه. لو نقلت المشروع، عدّل `AnalyticsFolder` من Manage Parameters في Power Query للمسار الفعلي، مع `/` في الآخر:

```text
C:/DEPI/DEPI-Data-Engineering-Project/depi_flight_pipeline/outputs/analytics/
```

الصفحات دلوقتي 3: overview، weather/quality، وsynthetic scale. النموذج فيه 9 جداول عمل، و14 مقياس DAX؛ جداول التاريخ الآلية ممكن تزود عدد ملفات TMDL.

ما تشغّلش bootstrap `build_powerbi_project.py` لتحديث تقرير محفوظ؛ هو بيمنع الكتابة فوق TMDL. تعديل تعريفات النموذج يدويًا يكون وDesktop مقفول وبعد حفظ نسخة، عشان التطبيق ما يكتبش فوق تعديلك.

قارن batch بأربع حجوزات وإلغاء واحد و4700 محصل. وفي صفحة الحجم قارن run الصحيح بالمليون و100 ألف و10% و250 مليون إجمالي أسعار. احفظ بـCtrl+S. النشر السحابي والـgateway والتحديث المجدول مش متجهزين تلقائيًا.

## 11. تعدّل فين؟

| نوع الشغل | المكان والفحص |
|---|---|
| شكل الواجهة | `static/index.html`, `style.css`؛ افحص موبايل 390px وRTL/LTR |
| تفاعل/ترجمة | `app.js`, `i18n.js`؛ افحص بحث وحجز وإلغاء وتبديل اللغة |
| قواعد الحجز | `server.py`؛ اختبارات المعاملات والتكرار والسعة وOutbox |
| معالجة البيانات | `spark_apps/`؛ schema والعلاقات والمجاميع وreadback |
| جدولة | `airflow/dags/`؛ imports وdependencies وتشغيل فعلي مناسب |
| موارد وربط | Compose و`config/`؛ صحة الاتصال ومسارات mounts |
| Job | Java وtJava وBuild المصدّر؛ لازم يفضلوا متوافقين |
| تقرير | PBIR/TMDL أوDesktop؛ Refresh وتصفية وحسابات |

ملفات الواجهة mounted؛ غالبًا تحديث المتصفح يكفي. تعديل Python للخدمة يحتاج restart، واعتمادات جديدة تحتاج rebuild. تغيير schema في قاعدة موجودة يحتاج migration محسوبة؛ `CREATE TABLE IF NOT EXISTS` وحدها مش هتضيف العمود، وحذف volume مش migration.

## 12. بوابة الاختبار قبل ما تقول «خلصت»

من جذر المستودع، بعد ضبط مسار Java على جهازك:

```powershell
$env:JAVA_EXE = 'C:/Program Files/Eclipse Adoptium/jdk-11.0.33.10-hotspot/bin/java.exe'
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -v
git diff --check
```

الأوامر الجاية من `depi_flight_pipeline/airflow` وDocker متاح:

```powershell
docker compose exec -T booking-portal python /opt/portal/test_portal.py
docker compose exec -T airflow-scheduler airflow dags list-import-errors
docker compose exec -T namenode hdfs dfsadmin -report
```

اختبارات البوابة بتشتغل على قاعدة اختبار معزولة. اختبار `validate_streaming.ps1` بيضيف أحداث وبيوقف المستهلك مؤقتًا؛ نسّقه مع الفريق بدل تشغيله وسط ديمو زميلك. اختبارات unit مش بديل عن DAG وقراءة مستقلة وRefresh لما تعدّل التكامل.

القبول الكامل لجهاز جديد: موقع وحفظ → تسليم Kafka → حفظ وقراءة → DAG → تطابق PostgreSQL/CSV → Refresh. سجّل run واللقطة والتوقيت والنتيجة. بناء حزمة محمولة محتاج تجربة restore؛ وجود ZIP وحده مش إثبات استعادة.

## 13. شغل Git وتسليم Pull Request

اتفق على المهمة وصاحبها في Issue، واشتغل على فرعك من نقطة الفريق المعتمدة. احفظ شغلك وافحص الحالة قبل تبديل الفروع. ما ترفعش `.venv` أوكلمات مرور أوبيانات شخصية أوvolumes أوالنواتج الكبيرة.

في PR اكتب: المشكلة، التغيير، سبب الاختيار، طريقة التجربة، النتيجة، والحدود. لو غيرت schema اذكر تأثيرها على المصدر والمستهلك وMart وBI. راجع الفرق قبل `git add` وحدد الملفات المقصودة؛ ما تمسحش تغييرات غيرك أوتعمل force push لحل تعارض عادي.

الشرح الحالي مش دليل رفع أودمج جديد. تأكد إن الفرع اللي العضو هينزله فيه التغييرات فعلًا بدل الاعتماد على اسم حزمة قديمة.

## 14. الحفظ والنسخ الاحتياطي

مصدر الكود في Git، لكن حجوزات PostgreSQL وملفات HDFS وKafka وحالة checkpoint في تخزين Docker. تقرير Desktop يحتاج Save، وتصدير Talend منفصل عن تصميمه. النسخة الاحتياطية لازم تحدد هترجع كل جزء إزاي.

للإيقاف المعتاد استخدم مشغل الإيقاف المناسب أو`docker compose stop` من مجلد airflow. استأنف بالمسار الموثق. ما تستخدمش `down -v` لحفظ الحالة؛ ده بيمسح volumes.

backup محترم يشمل قاعدة التشغيل والتحليلات وmetadata المهمة وHDFS/checkpoint ونسخة المصدر وJob/BI مع run/snapshot وتاريخها. نسّق الكتابة أوإيقاف الخدمات قبل نسخ تخزين مترابط، وجرب restore في بيئة معزولة. ما تدّعيش إن حزمة اتجربت على جهاز تاني لمجرد إنها استُعيدت محليًا في فولدر مختلف.

## 15. تشخّص العطل منين؟

| المشكلة | أول فحص عملي |
|---|---|
| مفيش موقع | Docker ps وسجل booking-portal ومنفذ 8090 |
| حجز محفوظ ومعلق | Outbox المنتظر واتصال Kafka وسجل العامل |
| مفيش أحداث جديدة | producer وconsumer health وoffset/checkpoint |
| DAG فشل | task logs بتاعة أول مهمة فشلت، مش مجرد حالة النهاية |
| مرجع Talend فشل | التصدير وlib وcontexts وCSV contract |
| الطقس فشل | الشبكة/الوحدات/اكتمال الرد/ملف replay الصحيح |
| BI ملفه مش موجود | AnalyticsFolder ووجود الناتج وانتهاء التحديث |
| الأرقام مختلفة | source/filter وrun/snapshot ووقت Refresh |
| scale لا ينشر | PASS للطبقات ونجاح publisher وتطابق Gold |
| خدمات بطيئة | ذاكرة وقرص وعدد ملفات Parquet وتنافس Spark jobs |

شوف [شرح الكود](code_walkthrough_v03_eg.md) للتفاصيل و[دليل الحالة المحفوظة](../saved_state.md) و[التوثيق الأصلي](../team_handbook_ar.md) لباقي مراجع الإعداد. الحزمة دي ما بتضيفش متطلبات تنزيل جديدة ولا بتغير إعداد الجهاز تلقائيًا.
