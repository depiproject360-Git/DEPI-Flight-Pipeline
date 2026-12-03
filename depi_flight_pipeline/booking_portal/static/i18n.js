'use strict';
const english = {
  'رحّال | حجوزات الطيران':'Rahhal | Flight bookings', 'رحّال':'Rahhal',
  'مساحة السفر':'Your travel space', 'القائمة الرئيسية':'Main navigation',
  'احجز رحلتك':'Explore flights', 'حجوزاتي':'My bookings', 'نسخة تعليمية':'Educational demo',
  'رحلتك تبدأ من هنا.':'Your journey starts here.',
  'رحلات وركاب تجريبيون، وتجربة حجز مرتبطة بمسار البيانات الفعلي.':'Sample flights and passengers, connected to the project’s data pipeline.',
  'لا توجد تذاكر سفر أو مدفوعات حقيقية.':'No real tickets or payments.',
  'رحّال / لوحة السفر':'RAHHAL / TRAVEL DASHBOARD', 'وجهتك القادمة، أقرب.':'Your next destination, closer.',
  'حجوزاتي، بكل وضوح.':'Your bookings, at a glance.', 'بيئة تجريبية محلية':'Local demo workspace',
  'ملخص حجوزاتي':'Booking summary', 'كل الحجوزات':'All bookings', 'حجوزات هذه الواجهة':'Bookings in this workspace',
  'حجوزات مؤكدة':'Confirmed bookings', 'تأكيد تجريبي':'Simulated confirmation',
  'بانتظار التأكيد':'Awaiting confirmation', 'لم تكتمل المحاكاة':'Simulation pending',
  'ربط البيانات':'Data connection', 'جارٍ الاتصال':'Connecting', 'نتحقق من الخدمة':'Checking the service',
  'اكتشف مصر من السماء':'DISCOVER EGYPT FROM ABOVE', 'اختار وجهتك.':'Choose your destination.',
  'وخلّي الباقي علينا.':'We’ll take it from here.', 'من القاهرة للبحر الأحمر والأقصر.':'From Cairo to the Red Sea and Luxor.',
  'تجربة حجز بسيطة، من أول اختيار لحد المتابعة.':'Simple bookings, from choosing a flight to tracking it.',
  '٤ رحلات مرجعية · الأسعار بالجنيه المصري':'4 reference flights · Prices in Egyptian pounds',
  'القاهرة':'Cairo', 'الغردقة':'Hurghada', 'الأقصر':'Luxor', 'شرم الشيخ':'Sharm El Sheikh',
  'رحلات متاحة للتجربة':'Flights to try',
  'التواريخ التاريخية جزء من بيانات المشروع؛ ليست رحلات متاحة للبيع.':'Historical dates are part of the sample data. These flights are for demonstration only.',
  'تصفية الوجهة':'Filter destination', 'كل الوجهات':'All destinations', 'جارٍ تحميل الرحلات…':'Loading flights…',
  'الأسعار والعدد المتاح يخصّان محاكاة الواجهة فقط. المقاعد الفعلية والدفع وإصدار التذاكر غير مدمجين.':'Prices and capacity belong to this simulation. Real seats, payments and ticket issuance are not integrated.',
  'كل رحلة، في مكان واحد':'Every journey, in one place',
  'حجوزاتك محفوظة في قاعدة البيانات، حتى لو اتأخر إرسالها للتحليلات.':'Bookings stay saved in the database, even when delivery to analytics is delayed.',
  'بحث برقم الحجز أو الراكب':'Search by booking ID or passenger', 'ابحث في حجوزاتك':'Search your bookings',
  'تصفية حالة الحجز':'Filter booking status', 'الكل':'All', 'مؤكد':'Confirmed', 'قيد الانتظار':'Pending', 'ملغي':'Cancelled',
  'من الحجز إلى التحليلات':'From booking to analytics',
  'يُحفظ الحجز فورًا، ثم يُرسل إلى مسار البيانات. تقرير Power BI يعرض آخر لقطة منشورة، وليس تحديثًا لحظيًا.':'Bookings are saved immediately, then sent to the data pipeline. Power BI shows the latest published snapshot and requires refresh.',
  'جارٍ قراءة آخر لقطة…':'Reading the latest snapshot…', 'حجز جديد':'NEW BOOKING', 'إغلاق':'Close',
  'تفاصيل الرحلة':'Flight details', 'الراكب التجريبي':'Sample passenger', 'درجة السفر':'Travel class',
  'محاكاة طريقة الدفع':'Simulated payment method', 'إجمالي الحجز':'Booking total',
  'جنيه مصري · محاكاة بدون خصم أموال':'EGP · Simulation, no money charged',
  'باختيار «تأكيد الحجز» يتم حفظ سجل تجريبي. لا تدخل بيانات شخصية أو بيانات بطاقة بنكية.':'Confirming saves a sample booking. Do not enter personal information or bank card details.',
  'تأكيد الحجز التجريبي':'Confirm demo booking', 'إلغاء الحجز؟':'Cancel this booking?',
  'هيتم تحديث حالة الحجز وإرسال التغيير لمسار البيانات. لا يوجد استرداد مالي فعلي.':'The booking status will be updated and sent to the data pipeline. No real refund is processed.',
  'الاحتفاظ بالحجز':'Keep booking', 'إلغاء الحجز':'Cancel booking',
  'تعذر قراءة رد الخدمة':'Could not read the service response', 'الخدمة غير متاحة':'Service unavailable',
  'رحلة مرجعية مباشرة':'Direct reference flight', 'بتوقيت القاهرة':'Cairo time',
  'السعر التجريبي يبدأ من':'Demo fare from', 'جنيه مصري / راكب':'EGP / passenger', 'اختيار الرحلة':'Select flight',
  'لا توجد رحلات بهذه الوجهة.':'No flights match this destination.', 'راكب تجريبي':'Sample passenger',
  'أُرسل لمسار البيانات':'Sent to the data pipeline', 'محفوظ · في انتظار الإرسال':'Saved · Awaiting delivery',
  'لا توجد حجوزات مطابقة':'No matching bookings',
  'ابدأ باختيار رحلة من صفحة «احجز رحلتك» أو غيّر البحث.':'Choose a flight from Explore flights or change your search.',
  'متصل بالمسار':'Pipeline connected', 'الإرسال متأخر':'Delivery delayed',
  'لا توجد أحداث في الانتظار':'No events waiting', 'الاتصال غير متاح':'Connection unavailable',
  'لم تتوفر لقطة التحليلات بعد؛ الحجوزات التشغيلية محفوظة.':'No analytics snapshot yet. Operational bookings are saved.',
  'جارٍ حفظ الحجز…':'Saving booking…', 'تم إلغاء الحجز وحفظ التغيير.':'Booking cancelled and change saved.',
  'بطاقة تجريبية · تأكيد محاكى':'Demo card · Simulated confirmation',
  'نقدي · في انتظار التحصيل':'Cash · Awaiting collection', 'محفظة تجريبية · قيد الانتظار':'Demo wallet · Pending',
  'تعذر تحميل الرحلات. حدّث الصفحة لإعادة المحاولة.':'Could not load flights. Refresh the page to try again.',
  'أحداث في الانتظار':'{count} saved events awaiting delivery',
  'آخر نشر للتحليلات':'Latest analytics publication: {date}',
  'تم حفظ الحجز':'Booking #{id} saved. Track its status in My bookings.',
  'عنوان الخدمة غير مسموح':'This service address is not allowed', 'الصفحة غير موجودة':'Page not found',
  'الخدمة غير متاحة مؤقتًا؛ حاول مرة أخرى':'Service temporarily unavailable. Try again.',
  'الطلب غير مسموح':'Request not allowed', 'حجم الطلب غير صالح':'Invalid request size',
  'الحجز غير موجود':'Booking not found', 'الطلب غير موجود':'Request not found',
  'راجع اختيارات الحجز؛ القيم غير صحيحة أو الرحلة مكتملة':'Check your booking selections. A value is invalid or the flight is full.',
  'لم نتأكد من حفظ الطلب. أعد المحاولة بنفس الطلب لتجنب التكرار':'Saving could not be confirmed. Retry the same request to avoid a duplicate.',
  'انتهت مهلة الاتصال؛ حاول مرة أخرى':'The connection timed out. Please try again.',
  'تعذر الاتصال بالخدمة؛ حاول مرة أخرى':'Could not connect to the service. Please try again.',
  'الكاشير':'Cashier', 'الكاشير التجريبي':'Sandbox cashier', 'مفتاح الكاشير':'Cashier key',
  'دخول الكاشير':'Sign in as cashier', 'خروج الكاشير':'Sign out of cashier', 'تحديث العمليات':'Refresh operations',
  'سجّل التحصيل النقدي أو الاسترداد بعد مراجعة المبلغ. جميع العمليات تجريبية ومسجلة للمراجعة.':'Record cash collection or a refund after checking the amount. All operations are simulated and audited.',
  'تأكيد العملية التجريبية':'Confirm sandbox operation', 'رقم إيصال تجريبي':'Synthetic receipt reference',
  'راجع المبلغ قبل التأكيد. لا تستخدم إيصالات حقيقية أو بيانات بنكية.':'Check the amount before confirming. Do not use real receipts or bank information.',
  'تأكيد العملية':'Confirm operation', 'لا توجد عمليات للكاشير':'No cashier operations waiting',
  'تسجيل استرداد تجريبي':'Record simulated refund', 'تسجيل تحصيل نقدي':'Record cash collection',
  'بانتظار الدفع':'Awaiting payment', 'مدفوع تجريبيًا':'Paid in sandbox', 'الدفع لم ينجح':'Payment failed',
  'انتهت مهلة الدفع':'Payment deadline expired', 'الدفع ملغي':'Payment cancelled',
  'بانتظار الاسترداد التجريبي':'Simulated refund pending', 'تم الاسترداد التجريبي':'Refunded in sandbox',
  'سجل سابق':'Legacy record', 'كاش لدى الكاشير':'Cash at the cashier', 'بطاقة Sandbox':'Sandbox card',
  'مهلة الدفع':'Payment deadline', 'إكمال الدفع':'Complete payment', 'إعادة محاولة الدفع':'Retry payment',
  'فيزا / Mastercard · Sandbox بدون خصم أموال':'Visa / Mastercard · Sandbox, no money charged',
  'رحّال | دفع Sandbox':'Rahhal | Sandbox checkout', 'Sandbox · لا توجد أموال حقيقية':'Sandbox · No real money',
  'دفع حجز الطيران':'Flight booking payment', 'فيزا / Mastercard · محاكاة نتيجة بوابة الدفع':'Visa / Mastercard · Simulated gateway outcome',
  'المبلغ من سجل الحجز':'Amount from the saved booking', 'رقم الحجز':'Booking ID',
  'لا تدخل رقم بطاقة أو CVV. في الربط الحقيقي تنتقل إلى صفحة بوابة الدفع المعتمدة.':'Do not enter a card number or CVV. A live integration redirects you to the approved payment provider.',
  'محاكاة دفع ناجح':'Simulate successful payment', 'محاكاة رفض الدفع':'Simulate declined payment',
  'العودة إلى حجوزاتي':'Back to my bookings',
  'الكاشير غير مهيأ؛ شغّل إعداد Sandbox':'Cashier is not configured. Run the sandbox setup.',
  'حقول الطلب غير صحيحة؛ لا ترسل بيانات بطاقة':'Invalid request fields. Do not send card data.',
  'معرّف الطلب غير صالح':'Invalid request identifier', 'الحجز غير متاح للدفع':'Booking is not payable',
  'انتهت مهلة الدفع؛ أنشئ حجزًا جديدًا':'Payment deadline expired. Create a new booking.',
  'عملية الدفع غير موجودة':'Payment not found', 'قيم إشعار الدفع غير صحيحة':'Invalid payment notification values',
  'المبلغ أو العملة لا يطابقان الحجز':'Amount or currency does not match the booking',
  'رقم الإيصال التجريبي غير صالح':'Invalid synthetic receipt reference',
  'طلب التحصيل مكرر بمحتوى مختلف':'Collection request was reused with different details',
  'الحجز النقدي غير موجود':'Cash booking not found', 'الحجز غير متاح للتحصيل':'Booking cannot be collected',
  'العملية غير متاحة للاسترداد':'Payment cannot be refunded', 'انتهت الجلسة؛ حدّث الصفحة':'Session expired. Refresh the page.',
  'هذه العملية تحتاج صلاحية كاشير':'This operation requires cashier access',
  'رمز حماية الجلسة غير صالح؛ حدّث الصفحة':'Invalid session protection token. Refresh the page.',
  'بيانات الكاشير غير صحيحة أو غير مهيأة':'Cashier key is invalid or not configured',
  'اختار الدفع النقدي أو البطاقة التجريبية':'Choose cash or a sandbox card',
  'الدفع التجريبي غير مهيأ؛ شغّل إعداد Sandbox':'Sandbox payments are not configured. Run sandbox setup.',
  'اختار نتيجة تجريبية صحيحة':'Choose a valid sandbox outcome', 'طلبات كثيرة؛ انتظر قليلًا ثم حاول':'Too many requests. Wait and try again.',
  'إشعارات الدفع غير مهيأة':'Payment notifications are not configured',
  'توقيع إشعار الدفع غير صالح أو منتهي':'Invalid or expired payment notification signature',
  'صيغة إشعار الدفع غير صحيحة':'Invalid payment notification format', 'إشعار مكرر بمحتوى مختلف':'Duplicate event has different content',
  'صيغة الطلب غير صحيحة':'Invalid request format',
  'Economy':'Economy', 'Business':'Business', 'Flexible':'Flexible', 'Refundable':'Refundable', 'Standard':'Standard'
};
Object.assign(english, {
  'اكتشف العالم من السماء':'Discover the world from above',
  'أوروبا وأمريكا ووجهات حول العالم.':'Europe, the Americas and destinations worldwide.',
  'تجربة حجز اصطناعية مرتبطة بمسار البيانات.':'Synthetic bookings connected to the data pipeline.',
  '104 مسارات دولية · 20 دولة · الأسعار بالجنيه المصري':'104 international routes · 20 countries · EGP fares',
  'رحلات حول العالم':'Flights around the world',
  'رحلات اصطناعية للتجربة؛ ليست رحلات متاحة للبيع.':'Synthetic demonstration flights; not tickets for sale.',
  'مطار المغادرة':'Departure airport', 'دولة الوصول':'Destination country',
  'كل مطارات المغادرة':'All departure airports', 'كل الدول':'All countries',
  'الرحلات والأسعار والركاب بيانات اصطناعية للمشروع. التسوية بالجنيه المصري، ولا يوجد بيع تذاكر أو دفع حقيقي.':'Flights, fares and passengers are synthetic. EGP settlement is simulated; no real tickets or payments.'
});
const arabicFormats = {
  'All departure airports':'كل مطارات المغادرة',
  'All countries':'كل الدول',
  'Departure airport local time':'بتوقيت مطار المغادرة',
  'أحداث في الانتظار':'{count} أحداث محفوظة في انتظار الإرسال',
  'آخر نشر للتحليلات':'آخر نشر للتحليلات: {date}',
  'تم حفظ الحجز':'تم حفظ الحجز #{id}. تقدر تتابع حالته من حجوزاتي.',
  Economy:'الاقتصادية', Business:'رجال الأعمال', Flexible:'مرن', Refundable:'قابل للاسترداد', Standard:'عادي'
};
let language = 'ar';
try { if (localStorage.getItem('rahhal-language') === 'en') language = 'en'; } catch {}
function t(key, values = {}) {
  let result = language === 'en' ? (english[key] || key) : (arabicFormats[key] || key);
  return result.replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? ''));
}
function locale() { return language === 'en' ? 'en-GB' : 'ar-EG'; }
// Retain the original text nodes, including text beside selects and line breaks.
const staticText = [];
const walker = document.createTreeWalker(document.documentElement, NodeFilter.SHOW_TEXT);
while (walker.nextNode()) {
  const node = walker.currentNode;
  if (['SCRIPT', 'STYLE'].includes(node.parentElement?.tagName)) continue;
  const key = node.nodeValue.trim();
  if (Object.hasOwn(english, key)) staticText.push({node, key, original:node.nodeValue});
}
const staticAttributes = [];
document.querySelectorAll('[aria-label], [placeholder]').forEach(node => {
  for (const attr of ['aria-label', 'placeholder']) {
    const key = node.getAttribute(attr);
    if (key && Object.hasOwn(english, key)) staticAttributes.push({node, attr, key});
  }
});
function setLanguage(next) {
  language = next === 'en' ? 'en' : 'ar';
  document.documentElement.lang = language;
  document.documentElement.dir = language === 'ar' ? 'rtl' : 'ltr';
  staticText.forEach(({node,key,original}) => { node.nodeValue = original.replace(key,t(key)); });
  staticAttributes.forEach(({node,attr,key}) => node.setAttribute(attr,t(key)));
  document.querySelectorAll('[data-language]').forEach(button => {
    button.setAttribute('aria-pressed',String(button.dataset.language === language));
  });
  try { localStorage.setItem('rahhal-language',language); } catch {}
  window.dispatchEvent(new Event('languagechange'));
}
document.querySelectorAll('[data-language]').forEach(button => button.addEventListener('click',() => setLanguage(button.dataset.language)));
setLanguage(language);
