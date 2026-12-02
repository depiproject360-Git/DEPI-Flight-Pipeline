# نمشي في الكود سوا: كل ملف بيعمل إيه وبيوصل بإيه؟

نسخة شرح بالعامية المصرية — v03 — 29 نوفمبر 2026

[فهرس الحزمة](README.md) · [شرح الكود الأصلي](../code_walkthrough_v03_ar.md)

## 1. طريقة قراءة تخليك فاهم مش حافظ

افتح الملف اللي بنتكلم عنه جنب الدليل. لكل جزء جاوب أربع أسئلة: بيدخل له إيه؟ بيعمل إيه؟ بيطلع إيه؟ وإيه اللي يوقفه لو البيانات غلط؟ لو عرفت تجاوب دول، هتعرف تربطه بالجزء اللي بعده.

ابدأ بـCompose عشان تفهم البيئة، وبعده `server.py` و`app.js`، وبعدهم عقد الأحداث والمستهلك، ثم DAG وTalend والطقس والـMart والنشر، وفي الآخر scale وBI. [أوامر التشغيل الكاملة](team_handbook_eg.md) منفصلة عشان ما نخلطش شرح الدالة بتجهيز الجهاز.

## 2. خريطة سريعة للملفات

| المكان | هتلاقي فيه إيه؟ |
|---|---|
| `booking_portal/` | الموقع وAPI واختبارات الحجز |
| `producers/` | أحداث اصطناعية للاختبار المستمر |
| `streaming/` | صورة المستهلك واعتماديات Kafka وhealth |
| `spark_apps/` | تحميل وتحويل وتدفق وحجم وتحقق |
| `airflow/dags/` | ترتيب مهام التحليلات |
| `airflow/docker-compose.yml` | الخدمات وأسماؤها ومنافذها ومجلداتها |
| `config/` | إعدادات Hadoop/Hive |
| `data/` | المراجع والعينات |
| `talend/` | Java وتصميم Job وملفات الاستيراد |
| `scripts/` | تشغيل الخدمات ورفع البيانات والتحديث والنشر |
| `powerbi/` | PBIP وPBIR وTMDL وDAX |
| `outputs/` | نواتج محلية وworkspace وBuild Job |
| `portable/` | تشغيل وتسليم الحزمة المحمولة |
| `tests/`, `docs/`, `presentations/` | تحقق وشرح ومناقشة |

## 3. Compose هو خريطة التوصيل

افتح [docker-compose.yml](../../airflow/docker-compose.yml). كل service لها اسم بيبقى عنوان جوه شبكة Docker. الموقع يوصل `postgres:5432` و`kafka:9092`؛ المتصفح على Windows يوصل `localhost:8090`.

| ملف/فولدر عندك | اسمه جوه الحاوية | مين بيستعمله؟ |
|---|---|---|
| `data/` | `/opt/airflow/reference` | المرجع والبوابة والمنتج وTalend |
| `spark_apps/` | `/opt/airflow/spark_apps` | برامج Spark |
| `scripts/` | `/opt/airflow/scripts` | wrappers وأدوات الطقس والنشر |
| `outputs/analytics/` | `/opt/airflow/exports` | نتائج التحليلات وملف BI |
| `outputs/talend_build/` | `/opt/airflow/talend_build` | Job المصدر ومكتباته |
| `booking_portal/` | `/opt/portal` | خدمة الموقع |

الـmount مش عملية نسخ يدوية كل مرة؛ هو اللي بيخلي الملفات متاحة للحاوية. أما HDFS فله filesystem مستقل بيسكن في volumes، مش نفس فولدر CSV على Windows.

`airflow/Dockerfile` بيجهز Airflow وPySpark وJava. `streaming/Dockerfile` بيضيف kafka-python وموصل Kafka. خدمات init بتجهز التخزين وHive jars والـtopic. ده غير برامج العمل اللي بتفضل شغالة زي المستهلك والموقع.

## 4. الواجهة: من الزرار للطلب

افتح [app.js](../../booking_portal/static/app.js) ومعاه [index.html](../../booking_portal/static/index.html).

- `state`: ذاكرة الشاشة الحالية، زي الرحلة المختارة والفلاتر والحجوزات ومفتاح الطلب.
- `api()`: غلاف حول `fetch`، بيضيف headers ويفك JSON ويمرر رسالة الخطأ ومهلة الاتصال.
- `start()`: يجيب catalog ويبدأ refresh كل 5 ثوانٍ.
- `renderCatalog()` و`renderFlights()`: يملوا الاختيارات وكروت الرحلات.
- `renderBookings()` و`renderSummary()`: يعرضوا القائمة والعدادات وحالة التسليم.
- `renderDialog()`: يجهز نافذة تأكيد الحجز ورسائلها.
- `esc()`: يمنع النص الوارد إنه يتحول لـHTML تنفيذي أثناء العرض.

لما المستخدم يختار رحلة، الكود بيعمل UUID للطلب. إعادة المحاولة لنفس الاختيارات تحتفظ بيه؛ تغيير الاختيارات يغير المفتاح. الحجز الجديد بيتبعت لـ`POST /api/bookings`. بعدها بنعرض النتيجة ونعمل refresh للبيانات.

`i18n.js` للترجمة و`style.css` للتنسيق. لو أضفت نص، زوّد ترجمته وجرب اتجاهين الشاشة. البحث الحالي على أحدث قائمة جت من الخادم، والخادم بيحددها بـ200 حجز؛ مش بحث في تاريخ القاعدة كله.

## 5. API: `server.py` خطوة بخطوة

افتح [server.py](../../booking_portal/server.py). أول الملف imports وإعدادات جاية من environment. `REFERENCE` مكان CSV، و`PORT` منفذ الموقع، و`DB` إعداد اتصال PostgreSQL. ما تنسخش أسرار فعلية في الكود؛ القيم التجريبية تخص البيئة المحلية.

| الدالة | شرحها بالمصري |
|---|---|
| `connect()` | تفتح connection، تدير transaction، وفي الآخر تقفل الاتصال |
| `rows()` | تقرأ CSV مرجعي |
| `catalog()` | تجمع المراجع وتضيف وقت المغادرة UTC بعد تفسير التوقيت كالقاهرة |
| `initialize()` | تجهز قاعدة التشغيل والجداول لو مش موجودين والمخزون الابتدائي |
| `reference()` | تتأكد إن المعرف المطلوب موجود فعلًا |
| `event_for()` | تعمل JSON الحدث من الحجز والمراجع |
| `enqueue()` | تضيف الحدث لـOutbox في نفس cursor والمعاملة |
| `create_booking()` | تحقق وتكرار وسعة وسعر وحفظ وOutbox |
| `cancel_booking()` | تقفل الحجز وتلغيه مرة وتضيف تحديثه |
| `serialize()` | تجهز القيم لـJSON وتحافظ على booking ID كنص |
| `dispatch_once()` | تبعت أقدم حدث منتظر وتثبت ACK |
| `worker()` | تعيد الاتصال والإرسال مع انتظار عند التعطل |
| `Handler` | تربط GET/POST بالمنطق وترجع HTTP responses |

### ليه الأقفال والـtransaction؟

في `create_booking()` بيتعمل قفل استشاري على مفتاح الطلب عشان محاولتين في نفس الوقت ما يعملوش حجزين. بصمة المحتوى SHA-256 تفرق بين تكرار نفس الطلب واستعمال نفس المفتاح لطلب مختلف.

بعدين `FOR UPDATE` على مخزون الرحلة بيمنع طلبين يعدّوا السعة في نفس اللحظة. السعة الحالية 100 حجز غير ملغى. السعر جاي من الخادم: تذكرة `9002` سعرها 3200، والباقي 1500؛ مش بناخد سعر يبعته المتصفح ونثق فيه.

الحجز وسجل Outbox بيتحفظوا سوا. الإلغاء كمان بيعمل تحديث وحدث في معاملة واحدة. لو الحجز ملغي بالفعل، إعادة الإلغاء مش بتضيف حدث كل مرة.

### Outbox بيحل إيه وما بيحلش إيه؟

`dispatch_once()` بياخد قفل لعامل الإرسال ويختار أقدم سجل لسه متسلمش، ويبعت Kafka وينتظر النتيجة. بعد التسليم يسجّل offset ووقت التسليم. لو حصل crash في الفجوة بين ACK وحفظ العلامة، ممكن يتكرر نفس event ID؛ لازم نفهم إن idempotent producer مش ضمان لكل المعاملات بين نظامين.

### endpoints اللي الواجهة بتستخدمها

| Endpoint | وظيفته |
|---|---|
| `GET /api/catalog` | الرحلات والمراجع |
| `GET /api/health` | قاعدة شغالة وحالة اتصال العامل |
| `GET /api/bookings` | أحدث 200 حجز ومؤشر تسليم |
| `GET /api/summary` | حالات حجوزات البوابة وOutbox وآخر audit تحليلي متاح |
| `POST /api/bookings` | إنشاء أوإرجاع نفس الحجز عند retry |
| `POST /api/bookings/<id>/cancel` | إلغاء وتسجيل حدث تحديث |

جسم الإنشاء زي ده:

```json
{"flight_id":1001,"passenger_id":5001,"ticket_id":9001,"payment_id":1}
```

الخادم بيتحقق من Host وOrigin وJSON ورأس `X-Portal-Request: 1` وحجم الجسم. الإنشاء محتاج كمان UUID في `Idempotency-Key`. الإلغاء جسمه `{}` ومش محتاج نفس مفتاح الإنشاء. `initialize()` مش أداة migration لعمود جديد في قاعدة موجودة؛ دي مسؤولية إضافية لو الـschema اتغير.

## 6. المنتج وعقد Kafka

[producer.py](../../producers/producer.py) بيعمل `generate_flight_booking()` من المراجع، وبعدها `main()` يبعت events بـACK وretries وidempotence. `PRODUCER_COUNT=0` استمرار؛ العدد الموجب تشغيل محدود. فيه ملف health بوقت آخر نشاط.

`event_id` يعرّف رسالة، و`booking_id` يعرّف حجز، و`run_id` يربط رسائل تجربة واحدة. `contract_version=2` بيقول إن الحدث فيه حقول تفاصيل جديدة زي flight/ticket/payment/fare/currency.

خد بالك: `flight_status` جوه الحدث مستخدم كحالة **الحجز**، لكن في CSV الرحلات بيصف حالة **الرحلة**. نفس الاسم بس المعنى حسب المصدر. ما تحولش إلغاء حجز لإلغاء رحلة في التقرير.

[booking_events.py](../../spark_apps/booking_events.py) فيه schema والثوابت ومكان Parquet وcheckpoint واسم الجدول. حقول v2 الإضافية محفوظة في `raw_payload` وبنستخرجها بعدين، حتى لو مش أعمدة مستقلة في schema الأولي.

## 7. المستهلك `reciever.py`

الاسم ده مكتوب كده فعلًا؛ ما تصلحش تهجئته في أمر واحد وتسيب باقي المراجع. [الملف](../../spark_apps/reciever.py) بيستخدم `readStream.format('kafka')`، و`from_json` يفك الرسالة، وبيحفظ raw payload ومعاه topic/partition/offset/timestamps.

التحقق الأولي: event ID موجود، booking ID موجود، وقت موجود، العمر 0–120، والأصل غير الوجهة. غير الصالح بيتحفظ `is_valid=False`؛ مش بيتحذف، والـMart بيستبعده. التحقق الأعمق من المراجع والسعر في مرحلة لاحقة.

| الإعداد | معناه |
|---|---|
| `startingOffsets=earliest` | بداية الاستعلام الجديد؛ checkpoint الموجود هو مرجع الاستئناف |
| `failOnDataLoss=true` | الفقد يوقف التنفيذ بدل التجاوز الصامت |
| `maxOffsetsPerTrigger=1000` | حد دفعة القراءة، مش عدد كل الحجوزات |
| trigger كل 10 ثوانٍ | توقيت محاولة دفعة Streaming |
| `checkpointLocation` | حالة الاستعلام والتقدم، مش نسخة احتياطية لكل البيانات |

الناتج في `hdfs://namenode:9000/data/flight_bookings_stream/events`، والحالة في `/checkpoints/flight_bookings_stream_v1`. حذف checkpoint ممكن يعيد قراءة أحداث، فلا تستخدمه كزر «صلح التأخير».

[start_booking_stream.sh](../../scripts/start_booking_stream.sh) بيحدد موارد وموصلات Spark. [download_kafka_jars.py](../../streaming/download_kafka_jars.py) بيجهز الموصلات في البناء. [check_health.py](../../streaming/check_health.py) يراجع ملف نبض الخدمة. [register_booking_events.py](../../spark_apps/register_booking_events.py) يسجل Hive table فوق نفس Parquet؛ مش بيعيد نسخ الأحداث.

## 8. DAG: ترتيب مش حساب

في [batch_hive_pipeline.py](../../airflow/dags/batch_hive_pipeline.py) هتلاقي 6 tasks و`>>` اللي بيربط الترتيب:

```text
load_flight_tables -> register_streamed_bookings -> fetch_airport_weather
-> prepare_booking_reference -> build_booking_mart -> publish_analytics
```

الأولى والثانية والخامسة SparkSubmitOperator؛ الطقس والمرجع والنشر BashOperator. الـDAG يومي و`catchup=False` ودورة واحدة نشطة، ومحاولة إعادة واحدة بعد دقيقتين.

`batch_process_hive.py` بيقرأ ستة CSV من HDFS بـschema صريح ويحمل Hive overwrite. مش كل مراجع الـMart مقروءة من الجداول الخام دي؛ كود الـMart بيقرأ مراجع محلية صغيرة من الـmount كمان. `test_dag.py` مجرد فحص Airflow بطباعة رسالة.

## 9. Talend وJava: نفس التحويل بس تسليمين مختلفين

[FlightReferenceETL.java](../../talend/FlightReferenceETL.java) فيه `main()` تستقبل reference/output، و`run()` تعمل الشغل. header لازم يطابق عقد 9 أعمدة. الكود يقسم CSV غير مقتبس، ويرفض quoted fields بدل ما يفسرها غلط.

يتأكد من booking ID موجب وفريد، ومراجع passenger/flight/ticket/payment موجودة، ووقت ISO صالح، وحالة معروفة، وسعر غير سالب بدقة منزلتين، وEGP بعد توحيد الحروف. يكتب `booking_prepared.csv` وaudit. القيم دي مرجع تجريبي صغير، مش مليون سجل.

[build_talend_job.py](../../talend/build_talend_job.py) يضمن التحويل في `tJava` ويجهز XML/ZIP للاستيراد. JAR المرجعي لاختبارات مستقلة؛ Airflow بيستخدم **Studio export** بواسطة [run_talend_reference.sh](../../scripts/run_talend_reference.sh).

تعديل Java يحتاج توافق التصميم المضمن ثم إعادة استيراد وبناء وتصدير. لازم `flight_reference_etl` و`lib` يبقوا متجاورين تحت `outputs/talend_build`. الـwrapper يمرر مسارات الحاوية، ومش بيرجع تلقائيًا لنسخة jar تانية لو التصدير ناقص.

[validate_studio_output.py](../../talend/validate_studio_output.py) يقارن السجلات الكاملة وaudit بالمرجع. فتح Studio أوفحص XML مش دليل Run/Build؛ لكل مرحلة إثباتها.

## 10. جلب الطقس

[fetch_airport_weather.py](../../scripts/fetch_airport_weather.py): `fetch()` يعرف الأيام من الرحلات والإحداثيات من المطارات، ويطلب ERA5 daily من Open-Meteo. `request_json()` يعيد المحاولة لحد 3 مرات.

بنراجع الوحدات والقيم والعدد وتفرد airport/date. الناتج CSV وملف provenance فيه URL والرد ووقت الجلب. replay صريح بيرجع رد محفوظ يطابق URL ويحافظ على وقت الجلب الأصلي. فشل الشبكة مش مبرر لتوليد طقس عشوائي ونقول إنه خارجي.

## 11. قلب التحليلات: `build_booking_mart.py`

افتح [الملف](../../spark_apps/build_booking_mart.py). ده أهم جزء لفهم الرقم النهائي.

### `local_csv()`

بتقرأ المراجع الصغيرة على driver، وتبني Dataset عبر JVM وتحوّل الأنواع لـschema. ده مسار للمراجع الصغيرة، مش تعليمات نقرأ بها ملفات كبيرة كلها في ذاكرة Python. التحويلات الكبيرة SQL من غير Python UDF؛ وده بيتفادى اختلاف Python بين driver وworker.

### منطق `main()` بالترتيب

1. تقرأ `booking_prepared.csv` وباقي المرجع و`weather_external.csv`.
2. تقرأ أحداث Hive الصالحة، وتعمل cache/count عشان تثبت مجموعة الإدخال المقروءة للدورة دي.
3. تستخرج حقول v2 من `raw_payload`.
4. `row_number()` يرتب أحداث كل booking ID حسب Kafka timestamp ثم partition ثم offset ثم event ID تنازليًا، وتاخد `rn=1`.
5. ترفض v2 لو علاقاته أومبلغه أوعملته أوبيانات رحلته مخالفة للعقد.
6. تدمج batch وKafka بمفاتيح فيها المصدر؛ للأحداث القديمة هويات `legacy:` وحقول Unknown بدل تخمين بيانات.
7. تبني dimensions، وتربط origin/date للطقس، وتحسب fact.
8. تراجع النجمة، وتحفظ Hive، وتصدر CSV وmanifest.

الـtopic الحالي partition واحد. ترتيب timestamp/partition/offset مش ضمان ترتيب أعمال عالمي لو كبرنا لعدة partitions؛ ده يحتاج تصميم مقصود لعقد الحدث والمفتاح.

### مفاتيح النجمة

`booking_key` هو مفتاح fact. `passenger_key` و`flight_key` يربطوا الراكب والرحلة، و`ticket_key` و`payment_key` التذكرة والدفع. أصل ووجهة الرحلة مربوطين بـ`dim_airport.airport_key`، و`travel_date_key` بـ`dim_date.date_key`، و`weather_key` بالطقس.

### المقاييس جاية منين؟

- `cancelled_count`: 1 لو حالة الحجز Cancelled، غير كده 0.
- `collected_amount_egp`: fare لو Confirmed وEGP وpayment 1، وإلا صفر حسب النموذج التجريبي.
- `weather_available`: هل حصلت مطابقة طقس؟
- `details_complete`: هل ticket/payment/fare متاحين حسب القاعدة الحالية؟ مش تعريف شامل لكل جودة البيانات.
- `departure_delay_minutes`: فرق الفعلي والمقرر للرحلات Completed اللي عندها وقت فعلي.
- `otp_eligible` و`on_time_count`: أساس مقياس موزون بالحجوزات وحد 15 دقيقة، مش عد رحلات مستقلة.

### `validate_star()` و`export_frame()`

الأولى تفحص uniqueness وعدم وجود مفاتيح null أوorphan، وتتصالح مع مرجع 4/7600/1/4700. التانية ترفض أكثر من 100 ألف صف لكل جدول، وتكتب CSV مؤقت وتستبدله وتحسب SHA-256 والـschema وعدد الصفوف.

الـmanifest بيتكتب في الآخر وفيه snapshot ID والمجاميع. كل ملف بيتبدل لوحده؛ مش transaction واحدة لكل CSV. عشان كده Power BI يستنى الدورة تخلص، وناشر PostgreSQL يرفض hash مختلف.

## 12. ناشر PostgreSQL

[load_analytics_postgres.py](../../scripts/load_analytics_postgres.py) يراجع قائمة الجداول والـhashes، وبعدين ينشر الثمانية في `flight_analytics.analytics`. يستخدم COPY ويضيف PK/FK ويفحص الأعداد والمجاميع داخل transaction. ينشئ `booking_overview` و`refresh_audit`.

لو فشل، المعاملة ما تتثبتش. إعادة البناء هنا كاملة ومقصودة للـdemo؛ مش upsert تدريجي. وما تخلطش قاعدة `flight_portal` التشغيلية مع `flight_analytics` ولاmetadata Airflow. تقريرنا الحالي بيقرأ CSV حتى مع وجود نسخة PostgreSQL صحيحة.

## 13. كود الحجم: ليه ما جمعناش الخام على driver؟

[build_scale_dataset.py](../../spark_apps/build_scale_dataset.py) يولد IDs بـSpark SQL expressions، ويعمل broadcast للمرجع الصغير. لكل N بيضيف تحديثات إلغاء لواحد من كل عشرة، ويكتب Bronze. Silver أعلى event_version، وGold groupBy اليوم/الرحلة/الحالة.

`expected_counts()` تحسب المتوقع، وبعد الحفظ نقرأ كل طبقة ونفحص الأعداد وdistinct والمبلغ والإلغاء وorphans. لكل run مسار HDFS مستقل وجداول `flight_scale` ودليل `validation.json` محلي. وجود المسار قبل التشغيل يرفضه بدل overwrite.

[publish_scale_analytics.py](../../spark_apps/publish_scale_analytics.py) فيه وظيفتين مهمتين:

| الدالة | بتضمن إيه؟ |
|---|---|
| `validate_gold()` | مجموعات غير فارغة ومش فوق 10000، وعدد حجوزات وأسعار وإلغاءات مطابق للدليل |
| `publish()` | run ID صالح وPASS مطابق، قراءة Gold وترتيبه، كتابة ملف واحد كامل ثم `os.replace` |

`limit(10001).collect()` بيجمع **المجموعات المحدودة** عشان يكتشف التجاوز، مش مليون حجز. الملف النهائي `outputs/analytics/scale_powerbi/scale_gold.csv`. لو الطبقات نجحت والنشر فشل بعدها، دليل PASS للطبقات موجود لكن لازم تصلح النشر؛ ما تعرضوش كنجاح كامل لربط BI.

## 14. Power BI: الكود مش بس رسومات

`FlightAnalytics.pbip` بيشاور على Report، و`definition.pbir` بيربط التقرير بالـSemanticModel. PBIR JSON للصفحات والرسومات، وTMDL للجداول والعلاقات والمقاييس وPower Query.

`AnalyticsFolder` parameter جوه `expressions.tmdl`. `scale_gold.tmdl` بيقرأ `scale_powerbi/scale_gold.csv`. الـ9 جداول عمل في التقرير هم 8 تشغيلية وscale. جداول التاريخ الآلية مش مصادر حجوزات جديدة.

الـDAX التشغيلي أهمه COUNTROWS للـfact، وSUM للإلغاءات والتحصيل وDIVIDE للنسب. في scale نستعمل SUM(bookings) عشان الصف تجميعة. الجداول منفصلة عن fact التشغيلي؛ source slicer في overview مش مفتاح لخلط مليون الاختبار مع التشغيل.

العلاقة النشطة للمطار هي الأصل، والوجهة غير نشطة. لو كتبت measure للوجهة لازم تراعي تفعيل العلاقة المناسبة. الطقس اليومي مش برهان سببية للتأخير، وCollected مش total fares ولا كشف بنك.

[build_powerbi_project.py](../../powerbi/build_powerbi_project.py) bootstrap بيمنع استبدال TMDL المحفوظ. [add_scale_page.py](../../powerbi/add_scale_page.py) أضاف صفحة الحجم؛ إعادة تشغيله قد تستبدل تخصيصات نفس الصفحة. المصدر الكامل للمقاييس الحالية TMDL، و`measures.dax` مرجع للمقاييس التشغيلية القديمة.

## 15. كتالوج مساعدات التشغيل

| الملف | دوره |
|---|---|
| `start_flight_pipeline.ps1` | بناء/بدء الخدمات وتجهيز عينات HDFS |
| `load_data_to_hdfs.ps1` و`.sh` | رفع ملفات العينات حسب البيئة |
| `refresh_flight_analytics.ps1` | تشغيل DAG وانتظار حالته وإظهار اللقطة |
| `run_big_data.ps1` | تشغيل scale بموارد ومسارات مضبوطة والتحقق من التقرير |
| `resume_flight_project.ps1` | استئناف تثبيت قائم |
| `open_booking_portal.ps1` | فتح الواجهة، مع خيار تشغيل حسب المساعد |
| `start_talend_studio.ps1` | تحضير archive ومسارات أوطلب فتح Studio بالـJDK المحدد |
| `start_hive_metastore.sh` | تجهيز وبدء metastore حسب البيئة |
| `install_team_package.ps1` و`INSTALL_PROJECT.cmd` | مسار تثبيت حزمة الفريق؛ راجع نطاق الحزمة قبل استعماله |
| `portable/*.ps1` و`.cmd` | استعادة/تشغيل/إيقاف/فتح وفحص النسخة المحمولة |

## 16. تختبر أنهي جزء؟

| الملفات | الفحص |
|---|---|
| `test_reference_etl.py` | تشغيل Java فعلي ورفض بيانات مرجعية غلط |
| `test_weather_contract.py` | وحدات واكتمال وتكرار وprovenance/replay |
| `test_scale_contract.py` | أعداد الأحداث والتحديثات وحدود الإدخال |
| `test_scale_serving.py` | رفض Gold غير المتطابق أوالفاضي أوالمتجاوز للحد |
| `booking_portal/test_portal.py` | API ومعاملات وتكرار وسعة وOutbox في بيئة اختبار |
| `validate_hive_tables.py` | ناتج تحميل Hive |
| `validate_booking_stream.py` | تشغيل محدود: count وevent IDs وoffsets وصلاحية |
| `validate_streaming.ps1` | أحداث محدودة مع استئناف وفحص الربط |
| `validate_analytics.py` | readback لحجوزات معروفة في التحليلات |

تشغيل unit tests مش تشغيل كل Docker pipeline، وschema validation لملف BI مش بديل عن Refresh وعرض الأرقام. آخر اختبارات معروفة موثقة في [دليل المشروع](flight_project_documents_v03_eg.md)، ومراجعة المستند الحالي ما بتضيفش run جديد.

## 17. تتبع مثال: حجز اتعمل واتلغى

المتصفح يبعت طلب بمفتاح X. الخادم يحفظ booking B وevent E1. إعادة X بنفس المحتوى ترجع B. Outbox يبعت E1 ويتسجل في Parquet. إلغاء B يعمل event E2؛ كده عندنا حدثين لحجز واحد.

وقت تحديث الـMart، Spark يختار آخر حدث لـB، فيطلع صف fact واحد بحالة Cancelled. بعد نشر اللقطة وRefresh، عدد الحجوزات لا يزيد بسبب الإلغاء، لكن cancelled_count يعكس الحالة الأخيرة. ده هو الفرق بين عد الأحداث وعد الحجوزات.

لو عايز تضيف حقل، امشي عكس الرحلة دي: شكل الطلب والتحقق → حفظ ومعالجة schema → الحدث → المستهلك/raw payload → استخراج Mart → ناشر PostgreSQL → TMDL وDAX → اختبار. إضافة textbox لوحدها مش feature مكتملة في مسار بيانات.

## 18. نقاط تراجعها وأنت بتشرح

قول اسم المصدر والـgrain والوقت ووحدة القياس. فرّق بين توقيت القاهرة وUTC، وبين null وصفر، وبين تاريخ سفر وتاريخ وصول الحدث. إلغاء حجز مش إلغاء رحلة، وبيانات scale مش معاملات حقيقية. كده هتعرف تفسر اختلاف رقم بدل ما تحاول تطابق أعداد مختلفة المعنى.

[المصطلحات والتدريب](glossary_and_practice_eg.md) فيها أمثلة تراجع بيها فهمك، و[دليل الفريق](team_handbook_eg.md) فيه أوامر التشغيل وتسليم الشغل وتشخيص الأعطال.
