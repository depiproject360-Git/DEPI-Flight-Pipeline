# شرح كود مشروع الطيران وطريقة ربط مكوناته — v03

تاريخ المراجعة: 29 نوفمبر 2026. هذا الدليل مبني على الكود الموجود في مجلد `depi_flight_pipeline` بعد إضافة صفحة Big Data إلى Power BI. مخصص لفريق DEPI ولشرح المشروع أثناء المناقشة والتطوير.

نطاقه مشروع الطيران؛ مشروع المبيعات الموجود في جذر المستودع وتمارين الكورس مكونات مستقلة. النسخة الحالية تجربة محلية ببيانات حجوزات اصطناعية وطقس خارجي فعلي. الأرقام التاريخية في مستندات التحقق تخص اللقطة التي اختُبرت، وتتغير مع تحديث البيانات.
س
## 1. اقرأ الكود بهذا الترتيب

1. [docker-compose.yml](../airflow/docker-compose.yml): الخدمات والربط والشبكة والمجلدات المشتركة.
2. [server.py](../booking_portal/server.py): إنشاء الحجز وحفظه وإرسال الحدث.
3. [app.js](../booking_portal/static/app.js): تعامل المتصفح مع واجهة API.
4. [booking_events.py](../spark_apps/booking_events.py) ثم [reciever.py](../spark_apps/reciever.py): عقد الحدث واستهلاكه من Kafka.
5. [batch_hive_pipeline.py](../airflow/dags/batch_hive_pipeline.py): ترتيب مهام تحديث التحليلات.
6. [FlightReferenceETL.java](../talend/FlightReferenceETL.java) و[fetch_airport_weather.py](../scripts/fetch_airport_weather.py): تجهيز المرجع والطقس.
7. [build_booking_mart.py](../spark_apps/build_booking_mart.py) ثم [load_analytics_postgres.py](../scripts/load_analytics_postgres.py): بناء النموذج ونشره.
8. [build_scale_dataset.py](../spark_apps/build_scale_dataset.py) و[publish_scale_analytics.py](../spark_apps/publish_scale_analytics.py): اختبار الحجم وتوصيله بالتقرير.
9. [دليل Power BI](../powerbi/README.md): النموذج والمقاييس والتحديث.

## 2. الصورة الكاملة: أين تتحرك البيانات؟

```mermaid
flowchart TD
    UI[HTML / CSS / JavaScript] --> API[Python Booking API]
    API --> PG[PostgreSQL: flight_portal]
    PG --> OB[Transactional Outbox Worker]
    OB --> K[Kafka: flight_bookings]
    GEN[Synthetic Producer] --> K
    K --> SS[Spark Structured Streaming]
    SS --> H[HDFS: event Parquet + checkpoint]
    H --> HV[Hive: flight_data.booking_events]
    CSV[Reference CSV files] --> T[Talend reference ETL]
    CSV --> B[Batch CSV to Hive]
    W[Open-Meteo daily weather] --> M[Spark Booking Mart]
    T --> M
    HV --> M
    M --> A[Analytics CSV + manifest]
    A --> AP[PostgreSQL: flight_analytics]
    A --> BI[Power BI operational pages]
    S[Spark synthetic scale generator] --> BL[HDFS Bronze / Silver / Gold]
    BL --> PUB[Validated Gold publisher]
    PUB --> SC[scale_gold.csv]
    SC --> BP[Power BI scale page]
```

Airflow ينظم مسار تحديث التحليلات. الـStreaming يعمل كخدمة مستمرة منفصلة. تشغيل DAG لا يعني تشغيل مصدر Kafka من جديد، وتحديث Power BI لا يشغّل Spark تلقائيًا.

الربط الحالي بين Power BI والبيانات هو **استيراد ملفات CSV**. PostgreSQL نسخة تحليلية إضافية من اللقطة التشغيلية، وليس مصدر التقرير الحالي. لا يوجد اتصال مباشر بين Studio وPower BI؛ الملف الناتج من Talend يدخل Spark أولًا.

## 3. خريطة المجلدات

| المجلد | ماذا يحتوي ولماذا؟ |
|---|---|
| `booking_portal/` | Backend Python وواجهة رحّال، مع اختبار تكامل وقارئ تحقق للتحليلات |
| `producers/` | مولّد أحداث حجوزات اصطناعية لاختبار تدفق Kafka |
| `streaming/` | صورة التشغيل، تنزيل موصلات Kafka، ومراقبة صحة الخدمات |
| `spark_apps/` | برامج التحميل والتدفق والتحويل والتحقق وتوليد الحجم الكبير |
| `airflow/` | Docker Compose وDockerfile وDAGs وإعداد تشغيل الخدمات |
| `config/` | إعدادات Hadoop/Hive التي تقرؤها الخدمات |
| `data/` | عينات CSV اصطناعية وملفات المرجع والمطارات |
| `talend/` | مصدر Java وملفات استيراد Talend والـJAR المستقل للتحقق |
| `scripts/` | أوامر PowerShell وBash وPython للتشغيل والنشر والتحقق |
| `powerbi/` | مشروع PBIP وتقارير PBIR ونموذج TMDL ومولدات الإعداد الأولي |
| `tests/` | اختبارات عقد المرجع والطقس والحجم والنشر إلى BI |
| `outputs/` | نواتج محلية وworkspace ونسخة Job المصدّرة؛ ليست مصدر الكود الأساسي |
| `portable/` | مشغلات النسخة المحمولة ودليلها؛ تحتاج الحزمة الفعلية بالصور والبيانات |
| `docs/`, `presentations/` | الشرح وأدلة التشغيل والتحقق والعرض والمناقشة |

## 4. واجهة المستخدم: كيف تنادي Python؟

الملفات [index.html](../booking_portal/static/index.html) و[style.css](../booking_portal/static/style.css) يحددان شكل الصفحات. [i18n.js](../booking_portal/static/i18n.js) يدير الترجمة، و`app.js` يدير الحالة والتفاعل.

أهم أجزاء `app.js`:

| الجزء | وظيفته |
|---|---|
| `api()` | يستعمل `fetch` لنفس خادم الموقع، يرسل JSON ورأس `X-Portal-Request` ويتعامل مع الأخطاء ومهلة الاتصال |
| `start()` | يجلب قائمة المراجع ثم يبدأ تحديث الحجوزات والملخص كل 5 ثوانٍ |
| `renderFlights()` | يعرض الرحلات ويطبق فلتر الوجهة |
| `renderBookings()` | يعرض الحجوزات ويطبق البحث والحالة في المتصفح |
| `refresh()` | يجلب `/api/summary` و`/api/bookings` بالتوازي ويعيد رسم البيانات |
| إرسال نموذج الحجز | ينشئ الطلب ومعه `Idempotency-Key`؛ إعادة المحاولة لنفس الطلب تحتفظ بالمفتاح |
| تأكيد الإلغاء | ينادي مسار إلغاء الحجز ثم يحدّث القائمة |
| `esc()` | يهرب النصوص قبل إدخالها في HTML |

البحث يعالج القائمة التي رجعها الخادم، والخادم يرجع أحدث 200 حجز؛ لذلك ليس بحثًا شاملًا في كل تاريخ قاعدة البيانات. التحديث الدوري يعرض حالة الموقع؛ لا يجري Refresh لتقرير Power BI.

## 5. Backend: شرح `booking_portal/server.py`

الخادم مبني على `ThreadingHTTPServer` و`BaseHTTPRequestHandler`. يعتمد على `psycopg2` للمعاملات و`kafka-python` للإرسال. يبدأ `initialize()`، ثم عامل Outbox في Thread، ثم خادم HTTP.

### قاعدة التشغيل `flight_portal`

| الجدول | وظيفته |
|---|---|
| `inventory` | سعة الرحلة؛ المرجع الحالي يبدأ بـ100 مقعد لكل رحلة |
| `bookings` | الحجز وحالته وسعره ومفتاح الطلب وبصمة محتواه |
| `outbox` | الحدث المؤجل إرساله إلى Kafka ووقت الإرسال والـoffset |

`connect()` يفتح اتصالًا، ينفذ المعاملة، ثم يغلقه. `reference()` يتحقق أن اختيار الراكب والرحلة والتذكرة والدفع موجود في ملفات المرجع.

### دورة إنشاء الحجز

1. `create_booking()` يتحقق من UUID الخاص بالطلب ومن المعرفات.
2. يحسب بصمة SHA-256 للاختيارات. قفل استشاري داخل المعاملة يرتب المحاولات التي تحمل نفس المفتاح.
3. لو المفتاح موجود بنفس المحتوى يرجع الحجز السابق؛ اختلاف المحتوى مع نفس المفتاح يرفض الطلب.
4. يقفل صف مخزون الرحلة بـ`FOR UPDATE` ويقارن عدد الحجوزات غير الملغاة بالسعة.
5. يحسب السعر التجريبي: 3200 للتذكرة `9002`، وإلا 1500. الدفع `1` يعطي `Confirmed`، وغيره `Pending`.
6. يحفظ الحجز ويضيف الحدث إلى Outbox في **نفس المعاملة**.

`cancel_booking()` يقفل الحجز، يغير الحالة مرة واحدة، ويضيف حدث الإلغاء في نفس المعاملة. `serialize()` يحول التاريخ والأسعار والمعرف الكبير لصيغ مناسبة لـJSON، ويحجب حقول إعادة المحاولة الداخلية.

### لماذا Outbox؟

الحجز لا يضيع إذا تعطل Kafka بعد حفظه في PostgreSQL. `worker()` يعيد الاتصال، و`dispatch_once()` يرسل أقدم حدث غير مرسل، وينتظر ACK ثم يسجل وصوله. يوجد قفل لترتيب عمل المرسل. تعطل العملية بين ACK وتسجيل التسليم قد يعيد نفس الحدث؛ لهذا لا ندعي ضمان exactly-once على المشروع كله.

### عقد API

| الطلب | المدخلات/النتيجة |
|---|---|
| `GET /api/catalog` | المراجع والرحلات وموعد المغادرة المحول إلى UTC |
| `GET /api/health` | توفر قاعدة البيانات وحالة اتصال عامل Kafka |
| `GET /api/bookings` | أحدث 200 حجز مع مؤشر تسليم أحداثه |
| `GET /api/summary` | أعداد الحالات، الأحداث المنتظرة، وآخر نشر تحليلي إن توفر |
| `POST /api/bookings` | `flight_id`, `passenger_id`, `ticket_id`, `payment_id` ورأس `Idempotency-Key` |
| `POST /api/bookings/<id>/cancel` | جسم JSON مثل `{}`؛ يسجل حدث الإلغاء |

طلبات POST تتطلب JSON ورأس `X-Portal-Request: 1`، مع فحص Host وOrigin وحجم الجسم. الخدمة المحلية ليست نظام حجوزات إنتاجيًا متعدد المستخدمين ولا بوابة دفع فعلية.

## 6. المولّد وKafka وعقد الحدث

[producer.py](../producers/producer.py) يختار رحلة وراكبًا وتذكرة من المرجع، ويولّد حدثًا بإصدار `contract_version=2`. `PRODUCER_COUNT=0` يعني استمرار الإرسال؛ العدد الموجب يحدد تشغيلًا محدودًا. `acks=all` و`enable_idempotence=True` يحسّنان موثوقية إرسال المنتج ضمن إعداد Kafka الحالي.

الـTopic هو `flight_bookings`. داخل Docker العنوان `kafka:9092`، وعلى Windows العنوان المعلن `localhost:19092`. إعداد Kafka الحالي محلي بعقدة واحدة؛ ACK لا يثبت تحمل فقد عقدة أو أداء إنتاجي.

الحقول المحورية: `event_id` لتعريف الحدث، `booking_id` لتعريف الحجز، `run_id` لتعقب تشغيل المولّد، معرفات المرجع، وقت الحجز، السعر والعملة والحالة. اسم `flight_status` في **الحدث** يحمل حالة الحجز؛ أما `flight_status` في مرجع الرحلات فيصف الرحلة ويستعمل لحساب التأخير. هذه نقطة مهمة عند قراءة SQL.

[booking_events.py](../spark_apps/booking_events.py) يجمع الثوابت وSchema وجدول Hive. بعض حقول v2 لا تظهر كأعمدة منفصلة في Schema الأولي، لكنها محفوظة داخل `raw_payload` ويستخرجها بناء الـMart لاحقًا.

## 7. Streaming: شرح `reciever.py`

اسم الملف مكتوب بهذا الشكل في المشروع، ويجب الحفاظ عليه في أوامر التشغيل. يقرأ Kafka بـStructured Streaming، يحول JSON إلى أعمدة، ويحفظ النص الخام وtopic/partition/offset/timestamp.

صلاحية الصف الأولية تعتمد على وجود معرف الحدث والحجز ووقت المغادرة، وعمر بين 0 و120، واختلاف مطار الأصل والوجهة. الصف غير الصالح يُحفظ بعلامة `is_valid=False`؛ بناء الـMart يختار الصالح فقط. هذه بوابة أولية، والتحقق من مراجع v2 يأتي لاحقًا.

- البيانات: `hdfs://namenode:9000/data/flight_bookings_stream/events`.
- حالة الاستئناف: `hdfs://namenode:9000/checkpoints/flight_bookings_stream_v1`.
- الكتابة Parquet كل 10 ثوانٍ، وحد أقصى 1000 offset في الدفعة.
- `startingOffsets=earliest` مهم عند بدء استعلام جديد؛ وجود checkpoint سليم يحدد موضع الاستئناف.
- `failOnDataLoss=true` يوقف الاستعلام عند فقد بيانات offsets بدل تجاوزها بصمت.
- حالة التشغيل تكتب في `/tmp/streaming_status.json` ويقرؤها [check_health.py](../streaming/check_health.py).

[start_booking_stream.sh](../scripts/start_booking_stream.sh) يجمع JARs الموصل ويحدد Spark Master وذاكرة التنفيذ. [download_kafka_jars.py](../streaming/download_kafka_jars.py) ينزل اعتماديات الموصل أثناء بناء الصورة. [register_booking_events.py](../spark_apps/register_booking_events.py) يستدعي تسجيل جدول Hive الخارجي؛ التسجيل يصف مكان Parquet ولا ينسخ الأحداث مرة ثانية.

## 8. Airflow: ترتيب تحديث التحليلات

الـDAG الرئيسي `hdfs_to_hive_batch_pipeline` في `batch_hive_pipeline.py` مجدول يوميًا، مع `catchup=False` و`max_active_runs=1` ومحاولة إعادة واحدة بعد دقيقتين.

| الترتيب | المهمة | البرنامج والنتيجة |
|---|---|---|
| 1 | `load_flight_tables` | `batch_process_hive.py`: تحميل ستة CSV من HDFS إلى Hive باستخدام Schema صريح وoverwrite |
| 2 | `register_streamed_bookings` | تسجيل/تحديث جدول الأحداث الخارجي |
| 3 | `fetch_airport_weather` | طلب الطقس والتحقق من اكتماله ومصدره |
| 4 | `prepare_booking_reference` | تشغيل Job Talend المصدّر لإنتاج `booking_prepared.csv` |
| 5 | `build_booking_mart` | بناء النجمة والتحقق منها وتصدير CSV وmanifest |
| 6 | `publish_analytics` | نشر اللقطة التشغيلية داخل PostgreSQL بمعاملة |

المرجع الذي يقرأه الـMart يأتي أيضًا من mount محلي؛ تحميل CSV إلى Hive مسار تحميل batch مستقل داخل نفس DAG، وليس كل جدول خام في Hive مصدرًا مباشرًا لكل dimension. `test_dag.py` يطبع رسالة لفحص Airflow فقط، ونجاحه لا يثبت نجاح المشروع.

## 9. Talend: مصدر التحويل وفتحه وربطه

`FlightReferenceETL.java` يحتوي التحويل المرجعي. يقرأ CSV من 9 أعمدة غير مقتبسة، ينظف المسافات، ويرفض معرف حجز مكررًا أو غير موجب، أو مفتاحًا مرجعيًا مفقودًا، أو وقتًا غير صالح، أو حالة غير معروفة، أو سعرًا سالبًا/بدقة غير مدعومة، أو عملة غير EGP.

يكتب `booking_prepared.csv` و`reference_etl_audit.json`. [build_talend_job.py](../talend/build_talend_job.py) يضمّن التحويل داخل مكون `tJava` ويجهز ملفات `.item` و`.properties` وأرشيف الاستيراد. الـJAR المستقل يستخدم في الاختبارات؛ تنفيذ Airflow يستعمل **نسخة Build Job المصدّرة من Studio** عبر `run_talend_reference.sh`.

المشروع المفتوح محليًا في Studio هو `DEPI_FLIGHT_V03`، والـJob هو `flight_reference_etl 0.1`. المصدر القابل للاستيراد في `talend/`؛ مساحة العمل المحلية في `outputs/talend_workspace/`.

إعداد Context أثناء Run على Windows:

```text
reference_dir = C:/DEPI/DEPI-Data-Engineering-Project/depi_flight_pipeline/data
output_dir    = C:/DEPI/DEPI-Data-Engineering-Project/depi_flight_pipeline/outputs/studio_validation
```

بعد تغيير Java: أعد توليد ملفات الاستيراد، استورد التحديث إلى Studio، ثم Run وBuild Job، وضع بنية التصدير كما يحدد [دليل Talend](../talend/README.md) داخل `outputs/talend_build/`. تعديل مصدر Java وحده لا يحدث JAR المصدر الذي يشغله Airflow.

داخل الحاوية يمرر الـwrapper `reference_dir=/opt/airflow/reference` و`output_dir=/opt/airflow/exports`؛ مسارات `C:/...` لا تعمل داخل Linux. مسار Studio المحلي الحالي يستخدم JDK 11، بينما حاوية Airflow فيها Java 17. دور Talend هنا مرجع صغير، والتحويل الموزع الكبير ينفذه Spark.

## 10. الطقس الخارجي: شرح `fetch_airport_weather.py`

`fetch()` يستخرج أيام الرحلات من `flight.csv` وإحداثيات المطارات من `airport.csv`، ويطلب Open-Meteo Historical API بنموذج ERA5 وتوقيت القاهرة. يتحقق من الوحدات، اكتمال القيم وعدم تكرار airport/date، ثم يكتب `weather_external.csv` و`weather_provenance.json`.

`request_json()` يعيد المحاولة حتى ثلاث مرات. وضع replay اختياري وصريح يقرأ ردودًا محفوظة تطابق URL المطلوب ويحافظ على وقت الجلب الأصلي. لا توجد قيم طقس مختلقة عند انقطاع الاتصال. هذا طقس إعادة تحليل يومي، وليس رصدًا لحظة إقلاع الطائرة ولا إثباتًا لتسبب الطقس في التأخير.

## 11. بناء النجمة: شرح `build_booking_mart.py`

`local_csv()` يقرأ المراجع الصغيرة على الـdriver ويحولها إلى DataFrame عبر JVM. بقية التحويلات SQL وتعبيرات Spark؛ هذا يتجنب اعتماد التنفيذ على Python UDF بين driver وworker بإصدارات Python مختلفة.

منطق `main()`:

1. يقرأ الحجز المجهز والمراجع والطقس، ويثبت قراءة مجموعة الأحداث الحالية بعملية cache/count.
2. يختار `is_valid`، ويستخرج حقول v2 من JSON الخام.
3. يستخدم `row_number()` لكل `booking_id` بترتيب تنازلي لوقت Kafka ثم partition ثم offset ثم event ID لاختيار الحالة الأحدث. الترتيب الحالي يستفيد من topic ذي partition واحد؛ ليس ترتيبًا عالميًا لعدة partitions.
4. يرفض أحداث v2 المخالفة للمرجع والسعر والعملة والوقت.
5. يدمج المرجع والأحداث، مع مفاتيح `batch:<id>` و`kafka:<id>` لمنع تصادم مصدرين.
6. ينشئ dimensions وسجل `Unknown` عند الحاجة للأحداث القديمة، ويحسب fact على مستوى الحجز.
7. يشغّل `validate_star()` ثم يحفظ Hive ويصدر ملفات CSV وmanifest.

### الجداول والعلاقات

| الجدول | المفتاح/الربط من `fact_booking` |
|---|---|
| `dim_passenger` | `passenger_key` |
| `dim_flight` | `flight_key` |
| `dim_ticket` | `ticket_key` |
| `dim_payment` | `payment_key` |
| `dim_airport` | `origin_airport_key` و`destination_airport_key` إلى `airport_key` |
| `dim_date` | `travel_date_key` إلى `date_key` |
| `dim_weather` | `weather_key`، يجمع مطار الأصل ويوم السفر |
| `fact_booking` | `booking_key` فريد لكل مصدر وحجز؛ ليس صفًا لكل حدث Kafka |

الربط بين أصل الرحلة والمطار نشط في Power BI، وربط الوجهة غير نشط. حساب وجهة باستخدامه يحتاج منطق DAX مناسب. PostgreSQL يفرض المفتاحين كقيود مرجعية.

`validate_star()` يفحص تفرد المفاتيح، عدم وجود null في مفاتيح dimensions، عدم وجود orphan، وثوابت المرجع: 4 حجوزات، مجموع أسعار 7600، إلغاء واحد، وأسعار محصلة تجريبيًا 4700.

`export_frame()` يرفض أكثر من 100 ألف صف لكل جدول CSV. يستعمل ملفًا مؤقتًا لكل جدول ثم استبدالًا، ويحسب SHA-256 وعدد الصفوف وSchema. الـmanifest يكتب في النهاية؛ اللقطة ذات عدة ملفات ليست تبديلًا ذريًا واحدًا، فلا تحدث Power BI أثناء بناء الـMart.

## 12. نشر PostgreSQL: شرح `load_analytics_postgres.py`

يتأكد من وجود الجداول الثمانية المتوقعة ومطابقة hashes للـmanifest، ثم يتصل بقاعدة `flight_analytics`. داخل معاملة يعيد بناء جداول schema `analytics`، يحمل CSV باستخدام COPY، ويتحقق من الأعداد والمفاتيح والعلاقات والمجاميع.

ينشئ view `analytics.booking_overview` وسجل `analytics.refresh_audit` الذي يحفظ هوية اللقطة. الخطأ يلغي المعاملة. هذا تحديث كامل للـdemo، لا تنفيذ incremental/upsert. المصدر التشغيلي `flight_portal` منفصل عن قاعدة التحليلات وعن قاعدة metadata الخاصة بـAirflow.

## 13. الحجم الكبير ووصلة Power BI

`build_scale_dataset.py` يبدأ بـ`Spark.range` ويولد N حجزًا موزعًا دون تجهيز مليون سجل في Python. ينضم لأربع رحلات مرجعية باستخدام broadcast. ينتج أيام سفر اصطناعية على 28 يومًا وأسعارًا 100/200/300/400 جنيه بالتتابع.

| الطبقة | محتواها |
|---|---|
| Bronze | N حدث أولي + `ceil(N/10)` تحديث إلغاء، Parquet مقسم بالتاريخ |
| Silver | أحدث نسخة لكل حجز باستخدام `event_version`، مع بيانات الرحلة المرجعية |
| Gold | تجميع بحسب اليوم والرحلة والحالة: `bookings` و`total_fares` |

لكل تشغيل HDFS root مستقل: `/user/hive/warehouse/flight_scale_runs/<run_id>/`. يسجل جداول Hive في `flight_scale`، ويحفظ الدليل في `outputs/analytics/scale_runs/<run_id>/validation.json`. لا يعيد استخدام run ID موجودًا.

`expected_counts()` يحسب المتوقع. البرنامج يقرأ Parquet المكتوب مرة أخرى ويفحص العدد والتفرد والإلغاء والمفاتيح والأسعار والتطابق بين Silver وGold. لمليون حجز: 1.1 مليون حدث، و100 ألف إلغاء، وإجمالي أسعار 250 مليون جنيه لكل الحالات.

بعد نجاح التحقق، `publish_scale_analytics.publish()` يقرأ Gold ويحمل بحد أقصى 10001 مجموعة للكشف عن تجاوز حد 10000. `validate_gold()` يطابق المجموعات والأعداد والأسعار والإلغاءات مع دليل PASS. عند النجاح ينشر ملفًا كاملًا واحدًا باستبدال ذري:

```text
outputs/analytics/scale_powerbi/scale_gold.csv
```

صفوفه: `run_id, travel_date, flight_id, booking_status, bookings, total_fares`. التشغيل المتحقق `scale_v03_20261129c` يمثل مليون حجز في 56 مجموعة فقط. هذا يسمح للتقرير بعرض نتائج الحجم دون تحميل المليون سجل الخام إلى CSV. نجاح الطبقات وتسجيل PASS لا يكفي لإثبات النشر إذا فشل publisher بعدها؛ افحص خروج أمر التشغيل وملف الخدمة النهائي.

## 14. كود Power BI ومصدره

افتح [FlightAnalytics.pbip](../powerbi/FlightAnalytics.pbip). ملفات `.Report/definition` تحدد الصفحات والرسومات بصيغة PBIR JSON، و`.SemanticModel/definition` يحدد الجداول وPower Query وDAX والعلاقات بصيغة TMDL.

`AnalyticsFolder` في [expressions.tmdl](../powerbi/FlightAnalytics.SemanticModel/definition/expressions.tmdl) يشير إلى `outputs/analytics/` مع `/` أخيرة. Power Query يقرأ ملفات الجداول الثمانية، والجدول الجديد يقرأ:

```powerquery
File.Contents(AnalyticsFolder & "scale_powerbi/scale_gold.csv")
```

| المقياس | معناه في الكود |
|---|---|
| `Bookings` | عدد صفوف fact بعد اختيار أحدث حجز لكل مصدر |
| `Cancellation Rate` | مجموع cancelled_count / Bookings |
| `Collected EGP` | أسعار Confirmed المرتبطة بالدفع المرجعي 1؛ تحصيل اصطناعي |
| `Weather Coverage` | نسبة الحجوزات المطابقة لطقس خارجي يومي |
| `On Time Booking Rate` | مقياس موزون بالحجوزات على الرحلات Completed المؤهلة، خلال 15 دقيقة |
| `Average Departure Delay` | متوسط فرق وقت الإقلاع الفعلي والمقرر للصفوف المؤهلة |
| `Scale Bookings` | `SUM(scale_gold[bookings])`؛ عد المجموعات وحده سيعطي رقمًا خاطئًا |
| `Scale Cancellation Rate` | مجموع حجوزات Cancelled / مجموع حجوزات الحجم المختارة |
| `Scale Total Fares EGP` | مجموع أسعار كل الحالات؛ مختلف عن Collected EGP |

الصفحات: **Flight Booking Overview** و**Weather and Data Quality** و**Big Data - Synthetic Scale**. جدول scale منفصل عن النجمة التشغيلية ليظل معنى المقاييس واضحًا. Desktop قد ينشئ جدول تواريخ تلقائيًا له؛ لا يعني ذلك ربطه بحجوزات التشغيل.

`build_powerbi_project.py` مولد أولي قديم ويمنع استبدال النموذج المحفوظ TMDL. `add_scale_page.py` أضيف لإعداد صفحة الحجم؛ بعد حفظها من Desktop، عدّل التصميم من Desktop أو التعريفات بحذر، لأن إعادة المولد قد تستبدل تنسيق الصفحة التي ولّدها. `measures.dax` مرجع للمقاييس التشغيلية، والمصدر الحالي الكامل هو ملفات TMDL.

## 15. كيف Docker يربط كل ذلك؟

ملف Compose يعرف شبكة واحدة وخدمات بأسماء DNS داخلها. الـbind mounts تجعل الملفات نفسها متاحة بأسماء مختلفة على Windows وLinux.

| على Windows داخل مجلد المشروع | داخل الحاوية |
|---|---|
| `data/` | `/opt/airflow/reference` |
| `spark_apps/` | `/opt/airflow/spark_apps` |
| `scripts/` | `/opt/airflow/scripts` |
| `outputs/analytics/` | `/opt/airflow/exports` |
| `outputs/talend_build/` | `/opt/airflow/talend_build` |
| `booking_portal/` | `/opt/portal` في خدمة الموقع |

| الخدمة | من Windows | من الحاويات |
|---|---|---|
| الموقع | `http://localhost:8090` | `booking-portal:8090` |
| Airflow UI | `http://localhost:8080` | `airflow-webserver:8080` |
| Spark Master UI | `http://localhost:8081` | `spark-master:8080` |
| Spark Worker UI | `http://localhost:8082` | `spark-worker:8081` |
| Spark cluster | المنفذ 7077 منشور محليًا | `spark://spark-master:7077` |
| HDFS UI | `http://localhost:9870` | `namenode:9870` |
| HDFS filesystem | المنفذ 9000 منشور محليًا | `hdfs://namenode:9000` |
| Hive metastore | المنفذ 9083 منشور محليًا | `thrift://hive-metastore:9083` |
| Kafka | `localhost:19092` | `kafka:9092` |
| PostgreSQL | عبر `docker compose exec` في الإعداد الحالي | `postgres:5432` |

`localhost` داخل حاوية يعني الحاوية نفسها، وليس Windows ولا حاوية Kafka. إعداد `spark.driver.host` يتيح للـworker الرجوع للـdriver في `airflow-scheduler` أو `flight-streaming` حسب البرنامج.

`airflow/Dockerfile` يثبت Airflow 2.9.1 وPySpark 3.5.1 وموفر Spark وJava 17؛ صورة streaming تبني عليه وتضيف kafka-python والموصلات. خدمات init تجهز التخزين وHive jars وKafka topic. Volumes تحفظ HDFS وKafka وPostgreSQL بين مرات التشغيل. إيقاف الخدمات يختلف عن حذف volumes؛ لا تحذف التخزين لاستئناف مشروع قائم.

## 16. التشغيل العملي بالترتيب

كل الأوامر التالية من **جذر المستودع** `C:\DEPI\DEPI-Data-Engineering-Project`، وDocker Desktop يعمل. البرامج اللازمة داخل الحاويات؛ لا تحتاج تثبيت Airflow أو PySpark في Python الخاص بـWindows.

### أ. تشغيل الخدمات الموجودة

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\start_flight_pipeline.ps1 -SkipBuild
```

أول إعداد أو بعد تغيير Dockerfile يحتاج البناء: استعمل الأمر دون `-SkipBuild`. المساعد يشغّل الخدمات ويرفع عينات HDFS. راجع دليل Talend لتوفير Build Job محليًا قبل تشغيل DAG على نسخة جديدة.

### ب. الموقع وتدفق الأحداث

افتح `http://localhost:8090`، أنشئ حجزًا، وتابع انتقاله من انتظار الإرسال إلى الإرسال. المولّد المستمر مصدر ثانٍ للأحداث. علامة إرسال الحدث وحدها لا تثبت اكتمال تحديث النجمة أو التقرير.

### ج. تحديث التحليلات

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\refresh_flight_analytics.ps1
```

المساعد يشغل DAG وينتظر نجاحه، ثم يعرض ملخص الـmanifest. انتهاء مهلة المساعد لا يلغي DAG الجاري؛ افحص Airflow قبل بدء تشغيل جديد. افتح PBIP واضغط Refresh **بعد** نهاية التحديث.

### د. الحجم الكبير

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\depi_flight_pipeline\scripts\run_big_data.ps1 -Rows 1000000 -Partitions 8
```

يولد RunId جديدًا، يبني الطبقات وينشر Gold للتقرير. بعد نجاحه اضغط Refresh في Power BI ثم افتح صفحة الحجم. ابدأ بـ10000 صف على جهاز محدود. تشغيل الحجم ليس مهمة ضمن DAG اليومي الحالي.

### هـ. نقل المشروع لجهاز آخر

اضبط مسار `AnalyticsFolder` في Power BI، وContext المسارات في Talend، وتأكد من mount folders وتصدير Job. ملفات `portable/` مشغلات وقوالب؛ تحتاج حزمة النقل الفعلية بصور Docker والبيانات المحفوظة إن أردت التشغيل دون تنزيلها. [دليل النسخة المحمولة](../portable/README.md) و[دليل استعادة الحالة](saved_state.md) يشرحان ذلك.

## 17. مثال تتبع حجز واحد

اختيار رحلة من الموقع ينادي `POST /api/bookings`. تسجل المعاملة حجزًا Confirmed/ Pending وحدثًا داخل Outbox. العامل يرسل JSON إلى Kafka ويحفظ الـoffset. Streaming يحفظ الحدث الخام وحقوله في Parquet. بعد تشغيل DAG، Spark يختار أحدث حدث لهذا الحجز ويطابق flight/passenger/ticket/payment، ويضيف يوم السفر والطقس، ويكتب صف fact واحدًا.

إذا ألغيت الحجز، يسجل حدث جديد بنفس booking ID ومعرف حدث جديد. تحديث الـMart يختار الحالة الأحدث؛ لذلك يظل عدد الحجوزات لهذا المصدر والحجز واحدًا وتزيد علامة الإلغاء. بعد اكتمال النشر وRefresh في Desktop تظهر النتيجة. صفحة الحجم الاصطناعي لا تتغير بسبب الحجز اليدوي؛ مصدرها تشغيل scale الخاص بها.

## 18. ملفات التحقق وما الذي تثبته

| الملف | نطاق التحقق |
|---|---|
| `tests/test_reference_etl.py` | تنفيذ Java الحقيقي: المرجع الصحيح ورفض التكرار والمفاتيح المفقودة والسعر السالب والعملة المختلفة |
| `tests/test_weather_contract.py` | اكتمال الطقس والوحدات وإعادة التشغيل من provenance ورفض القيم الناقصة |
| `tests/test_scale_contract.py` | معادلة أعداد الأحداث والتحديثات وأحجام الإدخال غير الصالحة |
| `tests/test_scale_serving.py` | رفض اختلاف عدد/أسعار/إلغاءات Gold، أو snapshot فارغ/متجاوز للحد |
| `booking_portal/test_portal.py` | اختبارات تكامل PostgreSQL/HTTP والحجز وOutbox والتزامن؛ قاعدة اختبار معزولة |
| `booking_portal/validate_analytics.py` | قراءة تحقق من اللقطة التحليلية |
| `talend/validate_studio_output.py` | مقارنة ناتج Studio بالمرجع والتدقيق؛ ليس إثبات Build جديدًا بمفرده |
| `spark_apps/validate_hive_tables.py` | فحص جداول التحميل داخل Hive |
| `spark_apps/validate_booking_stream.py` | مطابقة run محدود وعدد الأحداث وتفرد IDs وoffsets وصلاحيتها |
| `scripts/validate_streaming.ps1` | سيناريو تدفق محدود واستئناف وإجراءات تحقق مسار البيانات |

لتشغيل اختبارات Python المحلية، من جذر المستودع ومع JDK الموجود على هذا الجهاز:

```powershell
$env:JAVA_EXE = 'C:/Program Files/Eclipse Adoptium/jdk-11.0.33.10-hotspot/bin/java.exe'
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -v
```

آخر تحقق في جلسة ربط Power BI: 13 اختبارًا ناجحًا، و29 تعريف PBIR مطابقًا لمخططات Microsoft، ونشر فعلي لـ56 مجموعة Gold تمثل مليون حجز. Desktop نفذ Refresh وعرض 1M و100K و10.0% و250.00M ثم حفظ المشروع. هذا الدليل مراجعة وشرح للكود؛ لا يسجل تشغيل DAG أو Run/Build Talend جديدًا.

## 19. لو عايز تعدّل: أي ملف يتغير؟

| المطلوب | الأماكن التي تراجعها معًا |
|---|---|
| إضافة حقل للحجز | API validation و`event_for` وOutbox وSchema/raw JSON واستخراجه في الـMart وعقد التصدير وTMDL والاختبارات |
| تعديل السعر/حالة الدفع | `create_booking()` ثم العرض في `app.js` وتعريف مقاييس الإيراد والتحقق المرجعي حسب النطاق |
| إضافة مطار/رحلة مرجعية | ملفات `data/` وعلاقاتها وطقسها ورفع HDFS؛ مولّد scale يفترض 4 رحلات ويحتاج تعديلًا مقصودًا |
| تعديل تنظيف المرجع | Java ثم توليد Talend واستيراده وإعادة Build وتحقق الناتج |
| تغيير موعد تحديث التحليلات | `batch_hive_pipeline.py` مع مراعاة مدة التنفيذ وعدم تداخل التحديثات |
| زيادة الحجم | `build_scale_dataset.py` وموارد Spark والتقسيم؛ حافظ على Gold صغيرًا وقابلًا للنشر |
| تعديل شكل التقرير | Desktop أو PBIR، وتعريف المقياس في TMDL عند تغيير الحساب |
| تغيير عناوين الخدمات | Compose ومتغيرات البيئة وSpark driver host وإعدادات Hadoop، وليس ملف الواجهة فقط |

## 20. أعطال شائعة ونقطة الفحص

| العرض | أين تبدأ؟ |
|---|---|
| الموقع لا يفتح | `docker compose ... ps` وسجلات `booking-portal` وعنوان 8090 |
| الحجز محفوظ والإرسال متأخر | عدد Outbox المنتظر وسجلات Kafka وعامل الموقع |
| الأحداث لا تظهر في Hive | streaming health وسجل consumer وcheckpoint وتسجيل external table |
| فشل مهمة المرجع | وجود Build Job وملفات lib والمسارات الممررة في wrapper |
| فشل الطقس | الاتصال والـprovenance والوحدات واكتمال الرد؛ لا تعوض المفقود بقيم عشوائية |
| فشل الـMart بعد تعديل schema | مراجع v2 والمفاتيح والتكرار وحد CSV ونتيجة `validate_star` |
| Power BI يعرض بيانات قديمة | اكتمال DAG ووقت manifest ومسار AnalyticsFolder ثم Refresh |
| صفحة الحجم فارغة | وجود `scale_powerbi/scale_gold.csv` ونجاح publisher ثم Refresh |
| PostgreSQL نجح والتقرير لم يتغير | التقرير يقرأ CSV؛ تحقق من مصدره وتحديثه المحلي |
| run ID موجود بالفعل | اختر RunId جديدًا؛ لا تمسح مخرجات تشغيل سابق لتجاوز التحقق |

أوامر قراءة من جذر المستودع، إذا كان Docker على PATH:

```powershell
docker compose -f .\depi_flight_pipeline\airflow\docker-compose.yml ps
docker compose -f .\depi_flight_pipeline\airflow\docker-compose.yml logs --tail 80 booking-portal flight-streaming
docker compose -f .\depi_flight_pipeline\airflow\docker-compose.yml exec -T airflow-scheduler airflow dags list-import-errors
```

إذا لم يكن Docker على PATH، مساعدات PowerShell الحالية تبحث عن تثبيت Docker Desktop الخاص بالمستخدم. نجاح فحص البيئة أو DAG الاختباري أو فتح Studio لا يعادل نجاح جميع المراحل؛ اربط كل ادعاء بنتيجة مرحلته ودليلها.

## مراجع المشروع المكملة

- [دليل الفريق العربي](team_handbook_ar.md).
- [تفاصيل Kafka](kafka_streaming.md).
- [الربط التحليلي](analytics_integration.md).
- [شرح الحجم الكبير](big_data_v03.md).
- [كود وإعداد الموقع](../booking_portal/README.md).
- [Talend والتحقق من التصدير](../talend/README.md).
- [Power BI والتحقق الحالي](../powerbi/README.md).
- [حزمة مستندات v03](deliverables/v03/README.md).
