# دليل فريق مشروع حجوزات الطيران

إعداد وتسليم فني لفريق DEPI — إصدار 26 نوفمبر 2026

هذا الدليل يشرح مشروع الطيران داخل `depi_flight_pipeline`، وكيف يشغّله عضو جديد على جهازه، وكيف يعدّل الواجهة أو الخدمات أو التحليلات ويسلّم مساهمته للفريق. المشروع تعليمي محلي ببيانات مصطنعة ودفع محاكى. مكونات المبيعات والفيديو الموجودة بجوار هذا المجلد في المستودع مستقلة عنه.

توجد نسختان للتجهيز: الحزمة المحمولة لتشغيل لقطة مكتملة من المشروع، ونسخة Git للعمل الجماعي وتطوير المصدر. تثبيت البرامج وحده لا يثبت نجاح مسار البيانات؛ يجب أن تنجح مهام Airflow وقراءة النتائج كما يوضح الدليل.

## محتويات الدليل

1. فكرة المشروع ومسار البيانات.
2. البرامج والإصدارات حسب دور العضو.
3. إعداد Windows وWSL وDocker.
4. تشغيل الحزمة المحمولة على جهاز جديد.
5. تجهيز نسخة Git وبيئة التطوير.
6. التشغيل من المصدر وإدارة الخدمات.
7. استخدام الحجوزات وتحديث التحليلات.
8. تعديل الواجهة والخدمة الخلفية.
9. البيانات وKafka وSpark وAirflow.
10. العمل على Power BI.
11. العمل على Talend.
12. التحقق والاختبارات.
13. التعاون عبر GitHub.
14. الحفظ والنسخ الاحتياطي.
15. تشخيص الأعطال والمراجع.

يمكن مشاركة PDF للقراءة وWord للتعديل. النسخة النصية الحالية داخل المستودع هي المرجع للأوامر والروابط. الأوامر مكتوبة لـPowerShell؛ كل مجموعة تحدد المجلد الذي تعمل منه. استبدل أمثلة المسارات بمسار جهازك.

---

## 1 فكرة المشروع ومسار البيانات

واجهة رحّال تسمح باختيار رحلة وراكب تجريبي وفئة تذكرة وطريقة دفع محاكاة، ثم إنشاء حجز أو البحث فيه أو إلغائه. العربية والإنجليزية متاحتان من أعلى الواجهة. لا توجد حسابات مستخدمين أو إصدار تذاكر أو تحصيل أموال حقيقي.

### من الطلب إلى التقرير

عند إنشاء الحجز، تحفظ خدمة Python الحجز وحدثه داخل PostgreSQL في معاملة واحدة. مرسل outbox ينشر الحدث إلى Kafka بعد الحفظ، وينتظر تأكيد الوسيط. إذا تعطل Kafka يبقى الحدث محفوظًا لإعادة المحاولة. مفتاح Idempotency يمنع تكرار الحجز عند تكرار نفس الطلب.

```text
Browser -> Booking API -> PostgreSQL booking + outbox
Outbox -> Kafka flight_bookings -> Spark streaming
Spark streaming -> HDFS Parquet + checkpoint
Airflow -> Hive + weather + Talend -> Spark booking mart
Mart -> PostgreSQL analytics + CSV -> Power BI Refresh
```

يوجد أيضًا منتج حجوزات اصطناعي يعمل باستمرار، لذلك إجمالي التقرير قد يزيد دون استخدام الواجهة. عدادات الواجهة تخص حجوزات البوابة، بينما التقرير يجمع مصادر batch وKafka؛ لا يُشترط تساوي العددين.

### وظيفة كل مكون

| المكون | المسؤولية | موضعه داخل مجلد الطيران |
|---|---|---|
| Frontend | عرض الرحلات والحجوزات واللغتين | `booking_portal/static/` |
| Backend | API والتحقق والحفظ وoutbox | `booking_portal/server.py` |
| Kafka | استقبال أحداث الحجوزات | `airflow/docker-compose.yml` |
| Spark streaming | تحويل الأحداث إلى Parquet وحفظ checkpoint | `spark_apps/reciever.py` |
| HDFS وHive | الملفات والجداول التحليلية | `config/` و`spark_apps/` |
| Airflow | ترتيب المهام الست وجدولتها | `airflow/dags/batch_hive_pipeline.py` |
| Talend | تجهيز مرجع الحجوزات والتحقق منه | `talend/` |
| Power BI | التقرير والمؤشرات | `powerbi/` |

الاسم `reciever.py` مكتوب بهذا الشكل فعلًا في المشروع؛ راعِه عند فتح الملف أو تغيير المراجع. المصادر المرجعية تشمل airport وdate وflight وpassenger وticket وweather، ويضاف إليها booking وpayment لدورة التحليلات.

---

## 2 البرامج والإصدارات حسب دور العضو

### الجهاز المقترح

المسار الموثق هو Windows ‏64-bit بمعالج Intel أو AMD يدعم virtualization، وإصدار Windows تدعمه نسخة Docker Desktop المستخدمة. يُنصح بذاكرة 16GB أو أكثر، وتخصيص 8GB على الأقل لـDocker وWSL، و4 أنوية منطقية عند توافرها. وفّر 30GB إضافية على الأقل لبيانات Docker وصوره، بالإضافة لمساحة ZIP وفك الضغط؛ التطوير والبناء قد يحتاجان أكثر. هذه توصيات للمشروع وليست ضمانًا لأداء كل جهاز.

الحزمة تستخدم صور Linux x86_64؛ لم تُختبر كحزمة عامة على ARM أو macOS. ابدأ بمسار قصير محلي مثل `C:\DEPI` لتسهيل التشخيص. تم اختبار استعادة في مسار يحتوي مسافات وحروفًا عربية وعلامة &، لكن المسار المحلي القصير أسهل للفريق.

| البرنامج | تشغيل الحزمة | تطوير المصدر | ملاحظات |
|---|---|---|---|
| Docker Desktop وWSL 2 | مطلوب | مطلوب للمسار الكامل | Linux containers |
| Edge أو Chrome | مطلوب للواجهة | مطلوب لفحصها | الواجهة محلية |
| Git for Windows | غير مطلوب | مطلوب | حساب كل عضو وصلاحيات المستودع |
| VS Code | اختياري | موصى به | امتدادات Python وDocker حسب الدور |
| Python 3.12 | غير مطلوب للتشغيل | مطلوب للأدوات والاختبارات المحلية | بيئة `.venv` مستقلة |
| Node.js | غير مطلوب | غير مطلوب للواجهة الحالية | HTML وCSS وJavaScript مباشرة |
| Power BI Desktop ‏64-bit | للتقرير فقط | لتعديل التقرير | إصدار يدعم PBIP وTMDL وPBIR |
| JDK 11 | غير مطلوب للتشغيل | لتصميم Talend المختبر | JDK يتضمن java وjavac |
| Talend Studio متوافق | غير مطلوب للتشغيل | لتعديل وإعادة تصدير Job | راجع فصل Talend |

### الإصدارات المثبتة في وصف التشغيل

المصدر يثبت Airflow ‏2.9.1 مع Python ‏3.12، وPySpark وSpark ‏3.5.1، وSpark provider ‏5.0.0، وKafka ‏3.9.1، وHive ‏3.1.3، وHadoop ‏3.2.1، وPostgreSQL ‏14. اعتمادات البوابة هي `psycopg2-binary==2.9.9` و`kafka-python==2.2.21`.

تثبيت Airflow أو Hadoop أو Spark أو PostgreSQL على Windows يدويًا غير مطلوب؛ الخدمات موجودة داخل Docker. Java ‏17 المطلوب للتشغيل داخل صورة Airflow منفصل عن JDK ‏11 المستخدم في Studio على Windows. إصدار Studio الذي اختُبر هو Talend Open Studio for Big Data ‏8.0.1.20211109_1610 مع Temurin JDK ‏11.0.33.10؛ لا تنسخ هذا الرقم باعتباره أحدث إصدار متاح لكل جهاز.

---

## 3 إعداد Windows وWSL وDocker

### تفعيل الافتراضية وتثبيت WSL

افتح Task Manager ثم Performance ثم CPU، وتأكد أن Virtualization مفعلة. إذا كانت Disabled، فعّلها من BIOS أو UEFI وفق دليل الشركة المصنعة. إذا كان جهاز عمل مُدارًا، يلزم أن تسمح سياسته باستخدام Docker وWSL.

من PowerShell بصلاحيات المسؤول، عند عدم وجود WSL:

```powershell
wsl --install
```

أعد تشغيل الجهاز عند الطلب وأكمل إعداد التوزيعة إن ظهرت شاشتها. بعد ذلك تحقق وحدّث WSL:

```powershell
wsl --update
wsl --status
wsl --list --verbose
```

المطلوب backend من نوع WSL 2. ليس شرطًا ظهور توزيعة باسم docker-desktop-data في كل إصدار؛ طريقة تخزين Docker تختلف بين الإصدارات.

### إعداد Docker Desktop

نزّل Docker Desktop من الرابط الرسمي في آخر الدليل، وشغله وأكمل الإعداد الأول. اختر Linux containers واستخدام WSL 2 engine. إذا كانت نسخة Docker تعرض الذاكرة في Settings ثم Resources، اضبطها هناك؛ في إعداد WSL قد تُدار الذاكرة عبر WSL Settings أو الملف `%UserProfile%\.wslconfig`.

على جهاز بذاكرة 16GB، مثال إعداد WSL هو النص التالي. ادمجه مع الملف الموجود بدل مسح إعدادات سابقة؛ يؤثر على كل توزيعات WSL 2.

```ini
[wsl2]
memory=8GB
processors=4
swap=4GB
```

لتطبيق تعديل WSL احفظ أعمالك وأوقف حاوياتك أولًا، ثم اخرج من Docker Desktop وشغّل `wsl --shutdown` وأعد فتح Docker. هذا الأمر يوقف أيضًا توزيعات WSL الأخرى.

### فحص الجاهزية

من Terminal جديدة:

```powershell
docker version
docker compose version
docker info --format '{{.OSType}} {{.Architecture}}'
```

ينبغي ظهور Client وServer، وLinux ومعمارية x86_64 أو amd64. إذا لم يُعرف أمر docker، أغلق Terminal وافتحها بعد التثبيت. مساعدات المشروع تتعرف أيضًا على مكان التثبيت الشخصي المعتاد لـDocker Desktop. لا تغيّر firewall لفتح الخدمة للإنترنت؛ عناوين المشروع مصممة لـlocalhost.

---

## 4 تشغيل الحزمة المحمولة على جهاز جديد

هذه أسرع طريقة لعضو يريد عرض المشروع أو تجربة بياناته الحالية. الحزمة المنفصلة اسمها `DEPI_Flight_Portable_Windows_x64.zip` وحجم الإصدار الذي تم تجهيزه نحو 3.4GB. اطلب الملف الكامل من مسؤول التسليم؛ Git clone لا ينزله، وملفات `portable/` في Git قوالب تشغيل فقط.

### خطوات أول تشغيل

1. انسخ ZIP إلى جهازك، ثم فكّه بالكامل إلى مجلد مثل `C:\DEPI_Flight_Portable`. لا تشغّل الملفات من نافذة الأرشيف.
2. افتح `README_FIRST.html` واقرأ المتطلبات، ثم أكمل إعداد Docker وWSL.
3. اختياريًا شغّل `VERIFY_PACKAGE.cmd` قبل أول تثبيت لفحص بصمات الملفات.
4. دبل كليك `START_PROJECT.cmd` وانتظر رسالة READY. أول تشغيل يفحص الحزمة ويحمّل الصور المحفوظة ويستعيد وحدات التخزين الست؛ خصص 15 إلى 30 دقيقة أو أكثر على الأجهزة الأبطأ.
5. افتح `http://localhost:8090` للحجوزات و`http://localhost:8080` لـAirflow.

لا يلزم تنزيل Python أو Node أو Java أو Studio لتشغيل هذه الحزمة. يلزم Power BI Desktop فقط إذا أردت فتح التقرير. بعد إعداد Docker تكون صور التشغيل ولقطة الطقس داخل ZIP؛ تحديث الطقس من المصدر لاحقًا يحتاج إنترنت.

| الملف في جذر الحزمة | الوظيفة |
|---|---|
| `START_PROJECT.cmd` | بدء أو استئناف الخدمات وفتح الواجهة |
| `OPEN_BOOKINGS.cmd` | فتح رابط الحجوزات بعد التشغيل |
| `REFRESH_ANALYTICS.cmd` | تشغيل دورة مهام التحليلات الست |
| `OPEN_POWER_BI.cmd` | فتح مشروع التقرير بعد تثبيت Desktop |
| `STOP_PROJECT.cmd` | إيقاف الخدمات مع الاحتفاظ بالبيانات |
| `VERIFY_PACKAGE.cmd` | فحص حزمة البداية قبل تعديلها |

### ماذا يحفظ المشغل

الاستعادة الأولى تنشئ وحدات تخزين جديدة وتحفظ إيصال التثبيت. التشغيل التالي يعيد استخدام حجوزاتك الحالية ولا يستبدلها بلقطة ZIP. المشغل يعدّل مسارات Power BI وTalend إلى مكان فك الحزمة، ويرفض الكتابة فوق وحدات تخزين غير تابعة له أو صور مختلفة تحت نفس الاسم.

إذا كان نفس الجهاز يشغّل نسخة المشروع بالفعل، لا تبدأ حزمة ثانية على نفس المنافذ؛ أوقف النسخة الأخرى وحدد خطة عزل مع الفريق. لا تحذف volumes لتجاوز رسالة تعارض. رسالة الخطأ محفوظة في `portable_start.log`.

هذه نسخة زمنية من البيانات، وليست مزامنة تلقائية. نسخ ZIP الأصلي إلى جهاز آخر لا ينقل حجوزات أُنشئت بعد تجهيز ZIP. كما أن تغيير التقرير أو الكود يجعل بعض بصمات التحقق تختلف طبيعيًا.

---

## 5 تجهيز نسخة Git وبيئة التطوير

### الوصول للمستودع

المستودعان اللذان استُخدما للتسليم هما `depiproject360-Git/DEPI-Data-Engineering-Project` و`AhmedBoraie365/DEPI-Data-Engineering-Project`. كانا خاصين وقت التجهيز؛ يحتاج كل عضو صلاحية وصول ودعوة مقبولة. لا تشارك كلمات مرور الحسابات. اتفقوا على مستودع الفريق الذي يستقبل Pull Requests.

الإضافات الحالية رُفعت على فرع `feature/ahmed-runnable-components`. إذا لم تُدمج في main بعد، فإن تنزيل main وحده قد لا يعطي نفس المشروع. من مجلد عمل جديد مثل `C:\DEPI`، نفّذ:

```powershell
git clone --branch feature/ahmed-runnable-components https://github.com/depiproject360-Git/DEPI-Data-Engineering-Project.git
cd DEPI-Data-Engineering-Project
git status
git log -1 --oneline
```

كان Commit الحزمة المصدرية `8403449` قبل إضافة هذا الدليل. استخدم أحدث فرع معتمد من الفريق، ولا تثبت مرجعًا قديمًا إذا وُجد تسليم أحدث. بعد أن يوافق الفريق على نقطة البداية، أنشئ فرعًا خاصًا بك وفق فصل التعاون.

### Python للتطوير المحلي

ثبّت Python ‏3.12 وGit وVS Code من روابطها الرسمية. من جذر المستودع، وليس مجلد الطيران:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

اختر `.venv\Scripts\python.exe` من Python Select Interpreter في VS Code. التفعيل بـActivate ليس شرطًا. ملف requirements-dev لأدوات تطوير المستودع، وليس قائمة تثبيت Airflow على Windows. البوابة وSpark وDAG تعمل داخل الحاويات.

### الملفات التي لا يجلبها Git

لا يحتوي clone الجديد على صور Docker أو volumes أو analytics المولدة أو `.venv` أو تثبيت Studio أو تصديره الكامل بمكتباته. للتشغيل الكامل اختر أحد المسارين:

1. جهّز من المصدر، وابنِ تصدير Talend في Studio كما في الفصل 11، ثم ابنِ Docker وحمّل العينات.
2. استلم الحزمة المحمولة واعتمدها كبيئة تشغيل مستقلة؛ نفّذ تطوير المصدر في clone Git. نقل تغييرات الكود من clone إلى `project/` بالحزمة يجب أن يكون مقصودًا ومع اختبار، لأن مشغلها لا يعيد بناء الصور.

لا تنسخ `.git` أو `.venv` من جهاز آخر كبديل لإعداد بيئتك. إذا وفّر الفريق تصدير Studio جاهزًا، تحقّق من الإصدار والمصدر واحتفظ بمجلدي job وlib معًا، ثم ضعه في المسار الموثق.

---

## 6 التشغيل من المصدر وإدارة الخدمات

### شرط تصدير Talend

قبل تشغيل المكدس الكامل يجب وجود الملف التالي داخل مجلد الطيران:

```text
outputs/talend_build/flight_reference_etl/flight_reference_etl_0_1.jar
outputs/talend_build/lib/
```

إذا كان التصدير في `outputs/flight_reference_etl_0.1.zip` فقط، يفكّه مساعد البدء عند غياب jar. الملف الصغير `talend/flight_reference_etl.jar` للاختبارات المستقلة ولا يحل محل تصدير Studio في DAG.

### البدء لأول مرة

افتح Docker Desktop، ثم من جذر المستودع:

```powershell
cd .\depi_flight_pipeline
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_flight_pipeline.ps1
```

المساعد يبني الصور، ويبدأ الخدمات، وينتظر HDFS ثم يرفع عينات CSV. يحتاج البناء الأول إنترنت لتنزيل الصور وحزم Python وموصلات Kafka. بعد وجود الصور استخدم `-SkipBuild` فقط عندما لم تغيّر Dockerfiles أو الاعتمادات.

إذا كان Docker لا يصل لخدمة الطقس بينما Windows يصل لها، يمكن تشغيل المساعد مع `-ReplayWeather` بعد تجهيز `.venv` في جذر المستودع. هذا الخيار يجلب بيانات حقيقية من Windows أولًا، ثم يضبط replay صريحًا داخل الحاويات؛ ليس اختلاقًا لطقس بديل ولا خيارًا لتنزيل دون إنترنت.

### عناوين الخدمات

| الخدمة | العنوان على نفس الجهاز |
|---|---|
| الحجوزات | `http://localhost:8090` |
| Airflow | `http://localhost:8080` |
| HDFS NameNode | `http://localhost:9870` |
| Spark Master | `http://localhost:8081` |
| Spark Worker | `http://localhost:8082` |
| Kafka من Windows | `localhost:19092` ليس صفحة ويب |
| Hive Thrift | `localhost:9083` ليس صفحة ويب |
| Spark submit | `localhost:7077` ليس صفحة ويب |

HDFS يستخدم أيضًا المنفذين 9000 و9864. Kafka داخل شبكة الحاويات عنوانه `kafka:9092`؛ localhost داخل حاوية يشير إلى الحاوية نفسها. PostgreSQL يعمل على الشبكة الداخلية ولا يحتاج تثبيتًا محليًا أو منفذًا عامًا.

### الفحص والإيقاف

من `depi_flight_pipeline/airflow` استخدم `docker compose ps` و`docker compose logs --tail 80 <service>`، مع استبدال service باسم الخدمة. للإيقاف الذي يحتفظ بالبيانات استخدم `docker compose stop`. للاستئناف المعتاد من مجلد الطيران استخدم `resume_flight_project.cmd` أو سكربت `scripts/resume_flight_project.ps1`؛ هو خاص بالتثبيت المصدرّي الموجود مسبقًا. الحزمة المحمولة لها START وSTOP الخاصان بها، فلا تخلط وصفي Compose.

---

## 7 استخدام الحجوزات وتحديث التحليلات

### سيناريو عرض للفريق

1. افتح localhost:8090 وبدّل العربية والإنجليزية. اللغة محفوظة في متصفحك محليًا ولا تُوزّع مع ZIP.
2. اختر رحلة وراكبًا تجريبيًا وفئة تذكرة؛ Card يعني تأكيدًا محاكى دون تحصيل أموال. السعر يحسبه الخادم.
3. أنشئ الحجز واحتفظ برقمه كنص. ابحث عنه واختبر فلتر الحالة.
4. أنشئ حجزًا آخر وألغِه من الواجهة. لا تفترض إمكانية التراجع عن الإلغاء؛ استخدم سجلات عرض تجريبية.
5. راقب حالة outbox من الملخص. إذا كانت Kafka متوقفة فقد يبقى الحجز محفوظًا مع حدث منتظر حتى عودتها.
6. حدّث دورة التحليلات ثم حدّث Power BI وراجع المصدر والحالات.

### تشغيل مهام Airflow

في نسخة المصدر، من مجلد الطيران:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\refresh_flight_analytics.ps1 -TimeoutSeconds 1800
```

في الحزمة استخدم `REFRESH_ANALYTICS.cmd`. أو افتح Airflow وسجل بالمستخدم `airflow` وكلمة المرور التجريبية `airflow`، ثم فعّل DAG باسم `hdfs_to_hive_batch_pipeline` واضغط Trigger DAG. الإعداد الحالي يومي مع catchup=False وmax_active_runs=1؛ إذا كانت هناك دورة قيد التنفيذ قد ينتظر طلبك دوره.

### ترتيب المهام الست

```text
load_flight_tables
register_streamed_bookings
fetch_airport_weather
prepare_booking_reference
build_booking_mart
publish_analytics
```

المهمة الأولى تحمل الجداول المرجعية الستة، والثانية تسجل أحداث streaming المقروءة من HDFS. بعد الطقس وTalend يبني Spark نموذج الحجوزات، ثم ينشر PostgreSQL وCSV لقطة متحققة. افحص task logs عند فشل أي خطوة. ظهور Services ready أو دخول Airflow لا يعني أن المهام الست نجحت.

Power BI يعمل بنمط Import snapshot. الحجز الجديد لا يظهر فيه بمجرد الضغط على Refresh في المتصفح. انتظر نجاح DAG ثم اضغط Refresh داخل Power BI. ملفات البيانات تُكتب في `outputs/analytics`، فانتظر انتهاء الكتابة قبل قراءة التقرير.

---

## 8 تعديل الواجهة والخدمة الخلفية

### الواجهة

افتح `booking_portal/static/index.html` لبنية الصفحة، و`style.css` للشكل والاستجابة، و`app.js` للتفاعل وطلبات API، و`i18n.js` للترجمة. لا يوجد npm install أو build frontend في النسخة الحالية.

عند إضافة نص جديد أضف ترجمتين في نظام i18n واستعمل المفتاح في الشاشة بدل نص ثابت. اختبر RTL للعربية وLTR للإنجليزية، و390px للموبايل، والحوار المفتوح والبحث وفلاتر الحالة بعد تبديل اللغة. أسماء المراجع الأصلية لا تتحول تلقائيًا بالترجمة. في نسخة المصدر الملفات mounted داخل الحاوية؛ حدّث الصفحة، واستخدم Ctrl+F5 عند احتفاظ المتصفح بملف قديم.

### الخدمة الخلفية

`booking_portal/server.py` يستخدم خادم Python القياسي مع PostgreSQL وKafka. عند تعديل كود Python أعد تشغيل booking-portal من مجلد airflow:

```powershell
docker compose restart booking-portal
```

إذا غيّرت dependencies أو Dockerfile أعد بناء الصورة المناسبة في بيئة المصدر، ثم أعد إنشاء الخدمة. لا تستخدم --no-build وتتوقع تثبيت مكتبة جديدة. الحزمة المحمولة مصممة لإعادة تشغيل الصور المسجلة؛ سلّم تغييرات الاعتمادات في إصدار حزمة جديد بعد اختبارها.

### عقد API الذي يجب الحفاظ عليه

GET endpoints هي `/api/catalog` و`/api/bookings` و`/api/summary` و`/api/health`. الإنشاء عبر POST `/api/bookings` والإلغاء عبر POST `/api/bookings/{id}/cancel`.

```json
{"flight_id":1001,"passenger_id":5001,"ticket_id":9001,"payment_id":1}
```

طلبات التغيير تتطلب Content-Type من نوع application/json، ورأس `X-Portal-Request: 1`، ومفتاح UUID في `Idempotency-Key`. الطلب الجديد يرجع 201، وإعادة نفس الطلب بنفس المفتاح ترجع 200؛ استعمال المفتاح لمدخلات مختلفة مرفوض. أرقام booking_id في JSON نصوص للحفاظ على دقة الأرقام الكبيرة في JavaScript. جسم طلب الإلغاء `{}`.

### قواعد لا تكسرها عند الإضافة

يجب أن يظل حفظ الحجز وoutbox في transaction واحدة، والسعر من الخادم، وقفل المخزون يمنع تجاوز السعة التجريبية 100 حجز نشط لكل رحلة. حافظ على SQL parameterization والتحقق من Host وOrigin ومسارات الملفات المسموحة. بعض اختبارات فشل Kafka تستخدم mock؛ لا تصف نجاحها وحده بأنه اختبار broker فعلي.

إذا أضفت عمودًا إلى قاعدة موجودة، جهّز ترحيلًا يحافظ على السجلات وراجعه على نسخة معزولة؛ لا تعتمد على CREATE TABLE وحده لتغيير قاعدة سابقة، ولا تصف حذف volume بأنه ترحيل.

---

## 9 البيانات وKafka وSpark وAirflow

### عقود المدخلات

المرجع `data/booking.csv` يحتوي أربعة حجوزات مصطنعة تربط الراكب والرحلة والتذكرة والدفع. Grain المرجع حجز واحد لكل صف. Talend يتحقق من uniqueness والمفاتيح الخارجية والتوقيت ISO والحالة ومبلغ غير سالب وEGP. صيغة هذا المرجع CSV من دون quoted fields؛ الحقول المقتبسة مرفوضة عمدًا. راجع رؤوس الملفات الفعلية قبل إضافة عمود.

Kafka topic الحالي `flight_bookings` ذو partition واحدة في الإعداد المحلي. أحداث النسخة الثانية تحمل `contract_version=2` مع حقول تفاصيل إضافية داخل raw_payload. يحتفظ المستهلك بـKafka offsets وevent IDs. إعادة التشغيل تستخدم checkpoint؛ حذف checkpoint قد يعيد قراءة أحداث ويغيّر النتائج، لذلك لا تحذفه لحل تأخير عادي.

```text
HDFS landing: /data/flight_bookings_stream
HDFS checkpoint: /checkpoints/flight_bookings_stream_v1
Hive references: flight_data
Hive mart: flight_analytics
```

### النموذج التحليلي

| الجدول | معنى الصف |
|---|---|
| `fact_booking` | أحدث حالة للحجز داخل مصدره |
| `dim_passenger` | راكب مرجعي أو هوية قديمة معرّفة |
| `dim_flight` | رحلة مرجعية أو هوية رحلة قديمة |
| `dim_ticket` | خصائص التذكرة وUnknown |
| `dim_payment` | وسيلة وحالة دفع محاكى وUnknown |
| `dim_airport` | المطار |
| `dim_date` | تاريخ السفر |
| `dim_weather` | طقس يومي للمطار أو Unknown |

batch وKafka لهما namespace منفصل للمعرفات. أحدث حالة تُحدد باستخدام زمن Kafka ثم partition وoffset ثم event ID. البيانات القديمة قد تفتقد fare أوticket أوweather؛ يحتفظ النموذج بـUnknown أوnull ولا يخترع مبلغ مبيعات. النشر إلى PostgreSQL يتم transaction مع فحص checksums والعلاقات والإجماليات.

### أماكن الإضافة

أضف transformations في `spark_apps/`، وجدولة أو ترتيب مهام في `airflow/dags/`، وإعدادات Hadoop/Hive في `config/`، وأدوات تشغيل في `scripts/`. يفضل إضافة دالة أو عقد واضح واختبار حدود المدخلات بدل نسخ منطق مختلف في أكثر من ملف. إذا غيرت schema، حدّث المنبع والمستهلك وmart وناشر PostgreSQL وتقرير Power BI معًا.

الطقس من Open-Meteo ERA5 يومي عند إحداثيات المطارات، وليس رصدًا لحظة الإقلاع. عند تعديل المصدر حافظ على raw responses وURL والوحدات ووقت الجلب. الفشل يمنع نشر mart؛ لا تضف بيانات بديلة مصطنعة وتعرضها كطقس خارجي حقيقي.

---

## 10 العمل على Power BI

### الفتح لأول مرة

ثبّت Power BI Desktop ‏64-bit بإصدار يدعم المشروع المحفوظ. افتح `powerbi/FlightAnalytics.pbip` مع بقاء مجلدي Report وSemanticModel بجانبه. إذا طلب إصدار Desktop تفعيل خيارات المشروع أو التقرير المحسّن، اتبع توثيق Microsoft الموافق لذلك الإصدار وأعد فتح الملف.

في الحزمة يبدأ الضبط من `START_PROJECT.cmd` ثم `OPEN_POWER_BI.cmd`. في clone المصدر افتح Transform data ثم Manage Parameters وعدّل `AnalyticsFolder` إلى المسار الفعلي لمجلد `outputs/analytics/` مع slash في النهاية، مثل:

```text
C:/DEPI/DEPI-Data-Engineering-Project/depi_flight_pipeline/outputs/analytics/
```

إذا اختلفت أسماء القوائم حسب لغة Desktop، ابحث عن معامل AnalyticsFolder في Power Query؛ تعريفه النصي داخل `FlightAnalytics.SemanticModel/definition/expressions.tmdl`. احفظ نسخة قبل تعديل TMDL يدويًا، وأغلق Desktop أثناء تعديل التعريفات لتجنب تعارض المحرر مع الملف المفتوح.

### تحديث التقرير واستعماله

انتظر نجاح مهام Airflow الست، ثم اضغط Refresh داخل Desktop. الصفحة الأولى اسمها Flight Booking Overview، والثانية Weather and Data Quality؛ افتحهما من التبويبات أسفل اللوحة. احفظ بـCtrl+S قبل الإغلاق.

النموذج محفوظ بصيغة TMDL والتقرير PBIR، ويشمل ثمانية جداول أساسية وعلاقات ومقاييس DAX، وقد تظهر جداول تاريخ آلية إضافية في تعريفات Desktop. لا تعِد تشغيل `build_powerbi_project.py` لتحديث تقريرك؛ هو مولّد ابتدائي يرفض استبدال نموذج TMDL المحفوظ.

### قراءة المؤشرات بصورة صحيحة

Bookings هو عدد أحدث الحجوزات في النطاق المختار. Cancellation rate يقيس حجوزات ملغاة وليس رحلات ملغاة. Collected EGP هو مجموع fares للحجوزات Confirmed المرتبطة بمرجع Card/Paid المحاكى؛ لا يمثل كشف حساب أو refunds حقيقية.

Weather coverage يقيس الحجوزات التي لها مطابقة طقس. On time booking rate موزون بالحجوزات على رحلات Completed وبحد تأخير 15 دقيقة؛ لا تسمّه نسبة رحلات مستقلة. Mean departure delay هو متوسط التأخير الموقّع للحجوزات المؤهلة ذات الأزمنة المعروفة؛ بعض التأخير قد يكون سالبًا عند المغادرة المبكرة.

للمراجعة السريعة اختر source_system=batch: العينات الأربع المرجعية تعطي fares=7600 EGP، وإلغاء واحد، وcollected=4700 EGP. الإجمالي العام متغير لأن منتج Kafka يستمر. راجع `measures.dax` وmanifest اللقطة عند اختلاف نتيجة.

المشاركة المحلية لا تحتاج نشرًا سحابيًا. نشر التقرير على Power BI Service وتحديثه المجدول مهمة مستقلة قد تحتاج ترخيصًا وgateway وصلاحيات؛ لا يعني وجود PBIP أنها مُعدّة تلقائيًا.

---

## 11 العمل على Talend

### ما الذي يحتاج Studio

تشغيل الـJob المصدّر يتم داخل Airflow؛ Studio مطلوب للتعديل على التصميم وإعادة التصدير فقط. النسخة التي ثبت نجاحها محليًا هي Open Studio for Big Data ‏8.0.1.20211109_1610 مع Temurin JDK ‏11.0.33.10. استخدم JDK ‏11 يتضمن javac لهذه البيئة المختبرة، وتحقق من توافق Java إذا اخترت Studio آخر.

توقف توزيع Talend Open Studio رسميًا في 31 يناير 2024؛ لا يوجد رابط تنزيل رسمي جديد مضمون لنفس النسخة. استخدم نسخة متاحة للفريق بصورة مشروعة أو Studio مرخصًا/تجريبيًا من Qlik، وراجع توافقه. لا تجعل تنزيل executable مجهول شرطًا لتشغيل المشروع؛ الحزمة تحتوي التصدير الجاهز.

### الاستيراد والتشغيل

1. من جذر المستودع شغّل أمر PrepareOnly أدناه ليعيد تجهيز archive ومسارات جهازك.
2. افتح Studio وأنشئ مشروعًا محليًا مثل DEPI_FLIGHT حيث تسمح النسخة بذلك.
3. كليك يمين Job Designs ثم Import Items، واختر `talend/flight_reference_etl_import.zip` ثم علّم على `flight_reference_etl` واضغط Finish.
4. افتح Job بدبل كليك، ثم Contexts أسفل مساحة التصميم، وليس عقدة Contexts العامة يسار Repository.
5. اضبط reference_dir إلى `depi_flight_pipeline/data` وoutput_dir إلى `depi_flight_pipeline/outputs/studio_validation`. دبل كليك على خلية Value وعدّل المسار، أو وسّع العمود لرؤية نهايته.
6. Run ثم توقع Exit code 0 ورسالة أربعة حجوزات مرجعية صحيحة، وبعدها نفّذ قارئ التحقق.

```powershell
# Repository root
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_talend_studio.ps1 -PrepareOnly
.\.venv\Scripts\python.exe depi_flight_pipeline/talend/validate_studio_output.py
```

### تصدير Job لتشغيل Airflow

احفظ Job، ثم كليك يمين عليه وBuild Job. اختر Standalone Job وShell launcher: All وContext: Default. احفظ إلى `outputs/flight_reference_etl_0.1.zip`، ثم فكّه داخل `outputs/talend_build` مع بقاء مجلدي `flight_reference_etl` و`lib` متجاورين. لو ظهر تحذير unsaved editors اضغط Cancel واحفظ أولًا ثم أعد التصدير.

عند إعادة بناء job بعد تعديل، استبدل نسخة التصدير المحلية المقصودة بعد الاحتفاظ بالقديمة؛ مساعد البدء لا يستبدل مجلدًا مستخرجًا موجودًا تلقائيًا. `run_talend_reference.sh` يشغل export الفعلي ويستبدل contexts بمسارات Linux داخل الحاوية.

إذا كان التعديل في Java، الملف `talend/FlightReferenceETL.java` والمنهج المضمّن في tJava يجب أن يتوافقا. راجع `talend/README.md` لإعادة ترجمة jar وإعادة إنشاء archive ثم استيراد/بناء Studio. نجاح اختبارات Java أو XML وحده لا يثبت نجاح Studio؛ احتفظ بسجل Run وسجل standalone وقارئ النتائج.

---

## 12 التحقق والاختبارات

### بوابة قبول جهاز عضو جديد

يكون الإعداد مقبولًا بعد ظهور خدمة الحجز وقاعدتها ready، ونجاح إنشاء حجز واستخدامه من الواجهة، وتسليم outbox إلى Kafka، ونجاح المهام الست، وظهور نتائج اللقطة في PostgreSQL وCSV، ثم Refresh للتقرير. سجّل run_id وsnapshot_id ووقت الاختبار بدل نسخ إجمالي عام ثابت.

| التغيير | الفحص المطلوب قبل التسليم |
|---|---|
| توثيق | صلاحية الروابط والأوامر وgit diff --check |
| نص أو تنسيق واجهة | العربية والإنجليزية وRTL وLTR وموبايل وسيناريو البحث والحوار |
| Backend أو outbox | اختبارات API المعزولة ثم smoke حقيقي عند تغييرات التكامل |
| Kafka أو streaming | سيناريو 10+5 مع استئناف checkpoint |
| Talend أو مرجع | اختبارات رفض مدخلات وRun وexport/readback |
| mart أو النشر | DAG كامل وقراءة مستقلة وعلاقات وإجماليات |
| Power BI | Refresh وصفحتا التقرير وفلتر batch وحفظ التعريفات |

### أوامر فعلية

من جذر المستودع، مع Python ‏3.12 وJava ‏11+ متاحين للاختبارات المرجعية:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -v
git diff --check
```

إذا Java خارج PATH، اضبط JAVA_EXE للجلسة إلى مسار java.exe الصحيح. الاختبارات تتحقق من تشغيل Java والمدخلات المرفوضة وطقس replay؛ لا تثبت استيراد Studio.

من `depi_flight_pipeline/airflow` مع PostgreSQL جاهز:

```powershell
docker compose exec -T booking-portal python /opt/portal/test_portal.py
docker compose exec -T airflow-scheduler airflow dags list-import-errors
docker compose exec -T namenode hdfs dfsadmin -report
```

اختبارات البوابة السبعة تنشئ قاعدة معزولة باسم portal_test_UUID وتزيلها بعدها. فحص HDFS يجب أن يرى DataNode حية دون missing أوcorrupt blocks. من مجلد الطيران، `scripts/validate_streaming.ps1` يضيف 15 حدثًا تجريبيًا ويوقف المستهلك مؤقتًا ثم يستأنفه ويشغل DAG؛ نسّق هذا الاختبار على بيئة عرض مشتركة.

بعد إنشاء حجز مؤكد وآخر ملغى وتحديث التحليلات، استخدم من airflow الأمر التالي بعد استبدال المعرّفين الفعليين؛ لا تنفذ الأقواس كنص حرفي:

```powershell
docker compose exec -T booking-portal python /opt/portal/validate_analytics.py --confirmed CONFIRMED_ID --cancelled CANCELLED_ID
```

### ما الذي تم التحقق منه قبل هذا الدليل

سجلات 25 و26 نوفمبر توثّق التشغيل الكامل وتصدير Studio وتبديل اللغتين. اختُبرت الحزمة باستعادة ست volumes منفصلة ومجلد مختلف، ثم حجوزات وKafka وDAG كامل واستئناف يحفظ البيانات، وفُحصت ملفات ZIP الـ265 بالبصمات. لم تُختبر على جهاز فعلي ثانٍ. إعداد هذا الدليل ليس تشغيلًا جديدًا لكل اختبارات المشروع؛ يعيد العضو تنفيذ الفحوص المناسبة لتغييره.

---

## 13 التعاون عبر GitHub

### قبل التعديل

اقرأ README.md وCONTRIBUTING.md في جذر المستودع، ثم README المكون. اتفقوا في Issue على المهمة وصاحبها؛ يمكن تحديث docs/TEAM.md وفق الاتفاق، دون افتراض أسماء أدوار جديدة. احفظ أعمالك وافحص git status قبل تغيير الفرع. لا تستخدم reset أوforce push لمسح عمل غيرك.

إن كانت نقطة التكامل المعتمدة هي الفرع الحالي، وبعد تجهيز clone نظيف:

```powershell
git fetch origin
git switch feature/ahmed-runnable-components
git pull --ff-only
git switch -c feature/yourname-booking-search
```

لو دُمج المشروع في main، اتفقوا على البدء من main بدل الفرع أعلاه. استبدل yourname ووصف المهمة. لا تعملوا جميعًا على نفس الفرع من أجهزة مختلفة.

### بعد التعديل

```powershell
git status
git diff --check
git diff
git add depi_flight_pipeline/booking_portal
git commit -m "Improve booking search behavior"
git push -u origin feature/yourname-booking-search
```

مسار git add مثال لتغيير البوابة فقط؛ أضف الملفات المقصودة صراحةً. افتح Pull Request إلى main وفق CONTRIBUTING، واطلب مراجعة عضو آخر قبل الدمج. إذا كان عملك يعتمد على فرع لم يُدمج، وضّح الاعتماد واتفقوا على ترتيب الدمج لتجنب إعادة تقديم تغييرات غيرك.

### ماذا يكتب العضو في Pull Request

اكتب المشكلة والسلوك بعد التعديل، والملفات المهمة، والاختبارات والأوامر ونتائجها، وأي فحص لم تستطع تشغيله. لواجهة أرفق صور اللغتين، وللتحليلات run_id وsnapshot_id من دون بيانات حساسة. لا تقل pipeline passed لأن Docker اشتغل فقط.

لا ترفع passwords أوtokens أو.env أو.venv أوDocker volumes أوlogs أوanalytics generated أونسخة ZIP ‏3.4GB إلى Git. ارفع الكود والعينات المصطنعة وتعريفات Power BI وملفات Talend المصدرية المعتمدة فقط. تبقى exports الكبيرة والحزمة في موقع تسليم متفق عليه مع checksum وصلاحيات وصول.

إذا عدلت Power BI من Desktop، احفظ تعريفات Report وSemanticModel وتجاهل `.pbi` cache المحلية. إذا عدلت Talend داخل workspace خارجي، صدّر source items للمراجعة وحدث الملفات المقصودة في `talend/`؛ وجود التعديل في workspace وحده لا يحفظه في Git.

---

## 14 الحفظ والنسخ الاحتياطي

### أين توجد التغييرات

| نوع العمل | مكان الحفظ |
|---|---|
| الكود والترجمات وDAG | ملفات المصدر ثم Git commit/push |
| التصميم والتقرير | ملفات PBIP وReport وTMDL بعد Ctrl+S |
| تصميم Talend | workspace وsource items وتصدير standalone |
| الحجوزات وoutbox وAirflow | PostgreSQL Docker volume |
| الملفات وcheckpoint | HDFS NameNode وDataNode volumes |
| أحداث Kafka | kafka-data volume |
| Hive | metastore وclient-jars volumes |
| لقطة التقرير والطقس | outputs/analytics وoutputs/weather_input |

إغلاق الجهاز لا يجعل الملفات غير المحفوظة محفوظة تلقائيًا. احفظ المحررات وDesktop وStudio، ثم أوقف الخدمات بشكل منظم. Git يحفظ المصدر، لكنه لا ينسخ الحجوزات وvolumes. نسخ مجلد المشروع فقط لا يجلب البيانات الموجودة داخل قرص Docker الافتراضي.

### الإيقاف المعتاد

في الحزمة شغّل STOP_PROJECT.cmd، وفي المصدر استخدم docker compose stop من airflow. اترك Docker يكمل الإيقاف قبل إغلاق Windows. عند العودة افتح Docker ثم START الخاص بالحزمة أوresume الخاص بنسخة المصدر. shortcut بدء التشغيل الذي أُعد على جهاز صاحب المشروع لا يُثبّت تلقائيًا على جهاز زميل.

### نسخة احتياطية قابلة للاستعادة

النسخة الكاملة تحتاج مصدرًا محفوظًا، وتصدير Studio مع lib، وملفات التقرير، وoutputs المطلوبة، وأرشيف صور التشغيل، ولقطة متسقة لوحدات التخزين الست. أوقف الخدمات قبل تصوير volumes حتى لا تختلف بيانات PostgreSQL وHDFS وKafka عند الاستعادة. اطلب من مسؤول التسليم توليد حزمة جديدة بعد التغييرات واختبرها في volumes مستقلة.

قبل نقل USB، تحقّق من SHA256 مقابل ملف `.sha256` الذي يصاحب ZIP باستخدام:

```powershell
Get-FileHash -Algorithm SHA256 'C:\Downloads\DEPI_Flight_Portable_Windows_x64.zip'
```

احتفظ بنسخة أخرى على قرص مستقل أوموقع فريق معتمد. لا تستخدم `docker compose down -v` أوDocker factory reset أوحذف checkpoint كروتين إيقاف؛ هذه عمليات قد تزيل بيانات المشروع. إذا تحرك مجلد الحزمة على نفس الجهاز، شغّل START من مكانه الجديد ليعيد ضبط مساراته مع الاحتفاظ بالـvolumes الحالية.

---

## 15 تشخيص الأعطال والمراجع

### التشخيص من أقرب طبقة

| العرض | أول فحص وإجراء |
|---|---|
| docker غير معروف | Terminal جديدة وفحص التثبيت وPATH |
| لا يوجد Docker Server | افتح Desktop وانتظر Linux engine وافحص WSL |
| START يرفض volumes موجودة | توجد بيئة سابقة؛ لا تحذفها، نسّق عزلًا أو استعملها |
| المنفذ مستخدم | أوقف نسخة العرض الأخرى؛ تغيير المنافذ يحتاج تحديث الروابط والguards |
| Airflow يبدأ ببطء | افحص logs والذاكرة والمساحة؛ أول بدء قد يطول، تجنب تكرار البدء بالتوازي |
| Talend export missing | جهّز standalone job وlib في outputs/talend_build |
| No valid items to import | استخدم archive المشروع الصحيح المولّد ومعه talend.project |
| Import يظهر Job لكن Finish معطل | علّم مربع العنصر أوSelect All أولًا |
| فشل weather | افحص اتصال المصدر والوحدات/provenance؛ استخدم replay الموثق عند الحاجة |
| outbox لا يصل للصفر | افحص Kafka وbooking-portal logs؛ الحفظ المحلي يسبق التسليم |
| التقرير لا يجد CSV | نجاح DAG ومسار AnalyticsFolder ثم Refresh |
| التقرير لم يعرض حجزًا جديدًا | انتظار streaming ثم DAG ثم Refresh؛ تحقق من filters |
| HDFS دون DataNode أوالقرص ممتلئ | افحص dfsadmin -report ومساحة Docker والقرص المضيف |

عند طلب مساعدة أرسل اسم الفرع وcommit، ونظام الجهاز وذاكرته، والأمر والمجلد الذي شغّلته منه، واسم الخدمة أوtask، وrun_id، وآخر سطور الخطأ بعد إخفاء أي بيانات حساسة. هذه المعلومات أفيد من صورة نجاح Docker وحدها.

### ملفات المشروع المرجعية

من مجلد docs الذي يحتوي هذا الدليل: [التشغيل العام](../README.md)، [البوابة](../booking_portal/README.md)، [Kafka](kafka_streaming.md)، [التحليلات](analytics_integration.md)، [Talend](../talend/README.md)، [Power BI](../powerbi/README.md)، [الاختبارات](../tests/README.md)، [الحزمة المحمولة](../portable/README.md)، [الحفظ والاستئناف](saved_state.md)، [التحقق الكامل](full_runtime_validation_20261125.md). اقرأ الدليل الحالي قبل الاستشهاد بالكتب الأقدم التي كانت تصف مكونات لم تُنفذ بعد وقت كتابتها.

---

## تنزيلات وتوثيق رسمي

تمت مراجعة مراجع Docker وWSL وPower BI وإعلان Talend أثناء إعداد الدليل. متطلبات الشركات تتغير؛ راجع صفحة البرنامج الرسمية عند التثبيت، مع الحفاظ على توافق إصدارات المشروع.

- Docker Desktop: https://docs.docker.com/desktop/setup/install/windows-install/
- WSL installation: https://learn.microsoft.com/en-us/windows/wsl/install
- WSL memory settings: https://learn.microsoft.com/en-us/windows/wsl/wsl-config
- Git for Windows: https://git-scm.com/downloads/win
- VS Code: https://code.visualstudio.com/download
- Python for Windows: https://www.python.org/downloads/windows/
- Eclipse Temurin JDK: https://adoptium.net/temurin/releases/
- Power BI Desktop: https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop
- Power BI projects: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview
- Qlik Talend Open Studio notice: https://www.qlik.com/us/products/talend-open-studio

ملفات التشغيل والمنافذ والعقود المذكورة مأخوذة من المصدر الحالي. إصدار الحزمة نقطة زمنية مستقلة؛ وجود تحديثات لاحقة على GitHub لا يحدّث ZIP الذي لدى العضو تلقائيًا.
