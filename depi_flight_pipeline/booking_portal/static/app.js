'use strict';
const $ = id => document.getElementById(id);
const state = {catalog:null,bookings:[],flight:null,key:null,status:'',cancelId:null,loading:false,page:'explore',summary:null,notice:null,errors:{},session:null,cashierRows:[],cashierKey:null};
const paymentStates={Pending:'بانتظار الدفع',Paid:'مدفوع تجريبيًا',Failed:'الدفع لم ينجح',Expired:'انتهت مهلة الدفع',Cancelled:'الدفع ملغي',RefundPending:'بانتظار الاسترداد التجريبي',Refunded:'تم الاسترداد التجريبي',Legacy:'سجل سابق'};
const names = {CAI:'القاهرة',HRG:'الغردقة',LXR:'الأقصر',SSH:'شرم الشيخ'};
const statuses = {Confirmed:'مؤكد',Pending:'قيد الانتظار',Cancelled:'ملغي'};
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = value => Number(value).toLocaleString('en-US');
function notice(key,error=false,values={}) {
  state.notice={key,error,values};$('notice').hidden=false;
  $('notice').className=error?'error':'';$('notice').textContent=t(key,values);
}
function errorKey(error) {
  if(['TimeoutError','AbortError'].includes(error.name))return 'انتهت مهلة الاتصال؛ حاول مرة أخرى';
  return error instanceof TypeError?'تعذر الاتصال بالخدمة؛ حاول مرة أخرى':error.message;
}
function formError(id,key='') {state.errors[id]=key;$(id).textContent=t(key);}
async function api(path,options={}) {
  const response=await fetch(path,{signal:AbortSignal.timeout(15000),credentials:'same-origin',...options,headers:{'Content-Type':'application/json','X-Portal-Request':'1','X-CSRF-Token':state.session?.csrf_token||'',...(options.headers||{})}});
  let data;try{data=await response.json();}catch{throw Error('تعذر قراءة رد الخدمة');}
  if(!response.ok)throw Error(data.error||'الخدمة غير متاحة');return data;
}
function showPage(page) {
  state.page=page;$('explore-page').hidden=page!=='explore';$('bookings-page').hidden=page!=='bookings';
  $('page-title').textContent=t(page==='explore'?'وجهتك القادمة، أقرب.':'حجوزاتي، بكل وضوح.');
  document.querySelectorAll('.nav').forEach(b=>{b.classList.toggle('active',b.dataset.page===page);b.setAttribute('aria-current',b.dataset.page===page?'page':'false');});
}
function flightDate(f) {return new Date(f.scheduled_departure_utc).toLocaleString(locale(),{timeZone:f.departure_timezone||'Africa/Cairo',timeZoneName:'short',month:'long',day:'numeric',year:'numeric',hour:'2-digit',minute:'2-digit'});}
function renderFlights() {
  const dest=$('destination').value; const origin=$('origin').value; const country=$('country').value;
  $('flights').innerHTML=state.catalog.flight.filter(f=>(!dest||f.destination_airport_code===dest)&&(!origin||f.origin_airport_code===origin)&&(!country||state.catalog.airport_reference.find(a=>a.airport_code===f.destination_airport_code)?.country===country)).slice().sort((a,b)=>Number(b.flight_id)-Number(a.flight_id)).map(f=>`<article class="flight-card"><div class="flight-top"><span class="airline"><span class="airline-mark">✈</span>${esc(f.carrier_name)}</span><span dir="ltr">${esc(f.flight_number)}</span></div><div class="flight-route"><div class="airport-code">${esc(f.origin_airport_code)}<small>${esc(t(names[f.origin_airport_code]))}</small></div><div class="route-line"><i></i><small>${esc(t('رحلة مرجعية مباشرة'))}</small></div><div class="airport-code">${esc(f.destination_airport_code)}<small>${esc(t(names[f.destination_airport_code]))}</small></div></div><p class="fine-print">${esc(flightDate(f))} · ${esc(t('Departure airport local time'))}</p><div class="flight-bottom"><span class="price"><small>${esc(t('السعر التجريبي يبدأ من'))}</small>${money(f.economy_egp)} <small>${esc(t('جنيه مصري / راكب'))}</small></span><button class="primary book-flight" data-id="${esc(f.flight_id)}">${esc(t('اختيار الرحلة'))}</button></div></article>`).join('')||`<div class="empty">${esc(t('لا توجد رحلات بهذه الوجهة.'))}</div>`;
}
function passenger(id) {const p=state.catalog.passenger.find(p=>p.passenger_id===String(id));return p?`${p.first_name} ${p.last_name}`:t('راكب تجريبي');}
function renderBookings() {
  const search=$('search').value.toLowerCase();
  const list=state.bookings.filter(b=>(!state.status||b.status===state.status)&&`${b.booking_id} ${passenger(b.passenger_id)}`.toLowerCase().includes(search));
  $('bookings-list').innerHTML=list.map(b=>{
    const f=state.catalog.flight.find(f=>f.flight_id===String(b.flight_id));
    const hold=b.status==='Pending'&&b.expires_at?`${t('مهلة الدفع')}: ${new Date(b.expires_at).toLocaleTimeString(locale(),{hour:'2-digit',minute:'2-digit'})}`:'';
    return `<article class="booking-row"><div><span class="booking-id">#${esc(b.booking_id)}</span><h3>${esc(t(names[f.origin_airport_code]))} — ${esc(t(names[f.destination_airport_code]))}</h3><p>${esc(passenger(b.passenger_id))} · <span dir="ltr">${esc(f.flight_number)}</span><br>${esc(flightDate(f))}</p></div><div><span class="badge ${esc(b.status)}">${esc(t(statuses[b.status]))}</span><p>${money(b.fare)} EGP<br>${esc(t(paymentStates[b.payment_status]||'سجل سابق'))}<br>${esc(t(b.payment_method==='Cash'?'كاش لدى الكاشير':'بطاقة Sandbox'))}<br>${esc(hold)}<br>${esc(t(b.published?'أُرسل لمسار البيانات':'محفوظ · في انتظار الإرسال'))}</p></div><div class="booking-actions"><small class="fine-print">${new Date(b.created_at).toLocaleDateString(locale())}</small>${b.status==='Pending'&&b.payment_method==='Card'?`<button class="primary pay-booking" data-id="${esc(b.booking_id)}">${esc(t(b.payment_status==='Failed'?'إعادة محاولة الدفع':'إكمال الدفع'))}</button>`:''}${b.status!=='Cancelled'?`<button class="link-button cancel-booking" data-id="${esc(b.booking_id)}">${esc(t('إلغاء الحجز'))}</button>`:''}</div></article>`;
  }).join('')||`<div class="empty"><strong>${esc(t('لا توجد حجوزات مطابقة'))}</strong><br>${esc(t('ابدأ باختيار رحلة من صفحة «احجز رحلتك» أو غيّر البحث.'))}</div>`;
}
function renderSummary() {
  const summary=state.summary;if(!summary)return;
  $('stat-total').textContent=summary.total;$('stat-confirmed').textContent=summary.confirmed;$('stat-pending').textContent=summary.pending;$('nav-count').textContent=summary.total;
  $('sync-title').textContent=t(state.disconnected?'الاتصال غير متاح':summary.kafka_connected?'متصل بالمسار':'الإرسال متأخر');
  $('sync-detail').textContent=summary.queued_events?t('أحداث في الانتظار',{count:summary.queued_events}):t('لا توجد أحداث في الانتظار');
  $('snapshot').textContent=summary.analytics?t('آخر نشر للتحليلات',{date:new Date(summary.analytics.loaded_at).toLocaleString(locale())}):t('لم تتوفر لقطة التحليلات بعد؛ الحجوزات التشغيلية محفوظة.');
}
async function refresh() {
  if(state.loading)return;state.loading=true;
  try {const [summary,result]=await Promise.all([api('/api/summary'),api('/api/bookings')]);state.bookings=result.bookings;state.summary=summary;state.disconnected=false;renderSummary();renderBookings();}
  catch(e){state.disconnected=true;notice(errorKey(e),true);$('sync-title').textContent=t('الاتصال غير متاح');}
  finally{state.loading=false;}
}
function renderCatalog() {
  if(!state.catalog)return;
  const selected=Object.fromEntries(['passenger','ticket','payment','destination','origin','country'].map(id=>[id,$(id).value]));
  $('passenger').innerHTML=state.catalog.passenger.map(p=>`<option value="${esc(p.passenger_id)}">${esc(p.first_name)} ${esc(p.last_name)}</option>`).join('');
  $('ticket').innerHTML=state.catalog.ticket.map(item=>`<option value="${esc(item.ticket_id)}">${esc(t(item.booking_class))} · ${esc(t(item.fare_type))} · ${esc(item.baggage_allowance)}</option>`).join('');
  const methods={Card:'فيزا / Mastercard · Sandbox بدون خصم أموال',Cash:'نقدي · في انتظار التحصيل'};
  $('payment').innerHTML=state.catalog.payment.map(p=>`<option value="${esc(p.payment_id)}">${esc(t(methods[p.payment_method]||p.payment_method))}</option>`).join('');
  $('destination').replaceChildren(new Option(t('كل الوجهات'),''));
  [...new Set(state.catalog.flight.map(f=>f.destination_airport_code))].forEach(code=>$('destination').add(new Option(t(names[code]||code),code)));
  for(const [id,value] of Object.entries(selected))if([...$(id).options].some(o=>o.value===value))$(id).value=value;
  for(const a of state.catalog.airport_reference)if(!names[a.airport_code])names[a.airport_code]=a.city;
  for(const id of ['origin','country']){const keep=selected[id];$(id).replaceChildren(new Option(t(id==='origin'?'All departure airports':'All countries'),''));const values=id==='origin'?[...new Set(state.catalog.flight.map(f=>f.origin_airport_code))]:[...new Set(state.catalog.airport_reference.filter(a=>state.catalog.flight.some(f=>f.destination_airport_code===a.airport_code)).map(a=>a.country))];values.sort().forEach(v=>$(id).add(new Option(id==='origin'?`${names[v]||v} (${v})`:t(v),v)));if(values.includes(keep))$(id).value=keep;}
  renderFlights();renderBookings();
}
function selectedFare(){return state.flight?($('ticket').value==='9002'?state.flight.business_egp:state.flight.economy_egp):1500;}
function renderDialog() {
  $('total-price').textContent=`${money(selectedFare())} EGP`;
  if(state.flight){$('dialog-route').textContent=`${t(names[state.flight.origin_airport_code])} — ${t(names[state.flight.destination_airport_code])}`;$('dialog-date').textContent=flightDate(state.flight);}
  $('submit-booking').textContent=t($('submit-booking').disabled?'جارٍ حفظ الحجز…':'تأكيد الحجز التجريبي');
  for(const [id,key] of Object.entries(state.errors))$(id).textContent=t(key);
}
document.querySelectorAll('.nav').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.page)));
['destination','origin','country'].forEach(id=>$(id).addEventListener('change',renderFlights));$('search').addEventListener('input',renderBookings);
document.querySelectorAll('.filter').forEach(b=>b.addEventListener('click',()=>{state.status=b.dataset.status;document.querySelectorAll('.filter').forEach(x=>x.classList.toggle('active',x===b));renderBookings();}));
$('flights').addEventListener('click',e=>{const b=e.target.closest('.book-flight');if(!b)return;state.flight=state.catalog.flight.find(f=>f.flight_id===b.dataset.id);state.key=crypto.randomUUID();formError('form-error');renderDialog();$('booking-dialog').showModal();});
$('close-dialog').addEventListener('click',()=>$('booking-dialog').close());
$('ticket').addEventListener('change',renderDialog);
['passenger','ticket','payment'].forEach(id=>$(id).addEventListener('change',()=>{state.key=crypto.randomUUID();}));
$('booking-form').addEventListener('submit',async e=>{
  e.preventDefault();const button=$('submit-booking');button.disabled=true;formError('form-error');renderDialog();
  try {const result=await api('/api/bookings',{method:'POST',headers:{'Idempotency-Key':state.key},body:JSON.stringify({flight_id:state.flight.flight_id,passenger_id:$('passenger').value,ticket_id:$('ticket').value,payment_id:$('payment').value})});$('booking-dialog').close();notice('تم حفظ الحجز',false,{id:result.booking.booking_id});showPage('bookings');await refresh();if(result.booking.payment_method==='Card')await openCheckout(result.booking.booking_id);}
  catch(e){if($('booking-dialog').open)formError('form-error',errorKey(e));else notice(errorKey(e),true);}finally{button.disabled=false;renderDialog();}
});
async function openCheckout(id){const payment=await api(`/api/bookings/${id}/checkout`,{method:'POST',body:'{}'});window.location.assign(payment.checkout_url);}
$('bookings-list').addEventListener('click',async e=>{const pay=e.target.closest('.pay-booking');if(pay){pay.disabled=true;try{await openCheckout(pay.dataset.id);}catch(err){notice(errorKey(err),true);pay.disabled=false;}return;}const b=e.target.closest('.cancel-booking');if(!b)return;state.cancelId=b.dataset.id;formError('cancel-error');$('cancel-dialog').showModal();});
$('keep-booking').addEventListener('click',()=>$('cancel-dialog').close());
$('confirm-cancel').addEventListener('click',async()=>{
  const button=$('confirm-cancel');button.disabled=true;
  try{await api(`/api/bookings/${state.cancelId}/cancel`,{method:'POST',body:'{}'});$('cancel-dialog').close();notice('تم إلغاء الحجز وحفظ التغيير.');await refresh();}
  catch(e){formError('cancel-error',errorKey(e));}finally{button.disabled=false;}
});
window.addEventListener('languagechange',()=>{
  showPage(state.page);renderCatalog();renderSummary();renderDialog();
  if(state.notice){const n=state.notice;notice(n.key,n.error,n.values);}
  if(state.catalogFailed)$('flights').innerHTML=`<div class="empty">${esc(t('تعذر تحميل الرحلات. حدّث الصفحة لإعادة المحاولة.'))}</div>`;
});
async function start() {
  showPage(state.page);
  try{state.session=await api('/api/session');state.catalog=await api('/api/catalog');renderCatalog();await refresh();if(new URLSearchParams(location.search).has('payment'))showPage('bookings');setInterval(refresh,5000);}
  catch(e){state.catalogFailed=true;$('flights').innerHTML=`<div class="empty">${esc(t('تعذر تحميل الرحلات. حدّث الصفحة لإعادة المحاولة.'))}</div>`;notice(errorKey(e),true);}
}

async function loadCashier(){
  $('cashier-login').hidden=state.session.is_cashier;$('cashier-workspace').hidden=!state.session.is_cashier;
  if(!state.session.cashier_enabled){$('cashier-error').textContent=t('الكاشير غير مهيأ؛ شغّل إعداد Sandbox');return;}
  if(!state.session.is_cashier)return;
  const result=await api('/api/cashier/bookings');state.cashierRows=result.bookings;
  $('cashier-list').innerHTML=result.bookings.map((b,i)=>`<article class="cashier-row"><strong>#${esc(b.booking_id)} · ${money(b.amount_minor/100)} EGP</strong><p>${esc(t(paymentStates[b.payment_status]))}</p><button class="secondary cashier-action" data-index="${i}">${esc(t(b.payment_status==='RefundPending'?'تسجيل استرداد تجريبي':'تسجيل تحصيل نقدي'))}</button></article>`).join('')||`<p>${esc(t('لا توجد عمليات للكاشير'))}</p>`;
}
$('open-cashier').addEventListener('click',async()=>{$('cashier-dialog').showModal();$('cashier-error').textContent='';try{await loadCashier();}catch(e){$('cashier-error').textContent=t(errorKey(e));}});
$('close-cashier').addEventListener('click',()=>$('cashier-dialog').close());
$('cashier-login').addEventListener('submit',async e=>{e.preventDefault();const key=$('cashier-secret').value;$('cashier-secret').value='';try{const result=await api('/api/cashier/login',{method:'POST',body:JSON.stringify({key})});Object.assign(state.session,result);$('cashier-error').textContent='';await loadCashier();}catch(err){$('cashier-error').textContent=t(errorKey(err));}});
$('cashier-logout').addEventListener('click',async()=>{try{Object.assign(state.session,await api('/api/cashier/logout',{method:'POST',body:'{}'}));state.cashierRows=[];$('cashier-list').replaceChildren();await loadCashier();}catch(e){$('cashier-error').textContent=t(errorKey(e));}});
$('cashier-refresh').addEventListener('click',()=>loadCashier().catch(e=>$('cashier-error').textContent=t(errorKey(e))));
$('cashier-list').addEventListener('click',e=>{const button=e.target.closest('.cashier-action');if(!button)return;state.cashierSelection=state.cashierRows[Number(button.dataset.index)];state.cashierKey=crypto.randomUUID();$('receipt-reference').value='';$('cashier-command-error').textContent='';$('cashier-amount').textContent=`${money(state.cashierSelection.amount_minor/100)} EGP`;$('receipt-field').hidden=state.cashierSelection.payment_status==='RefundPending';$('cashier-command-dialog').showModal();});
$('close-cashier-command').addEventListener('click',()=>$('cashier-command-dialog').close());
$('cashier-command').addEventListener('submit',async e=>{e.preventDefault();const b=state.cashierSelection;const button=$('cashier-command-submit');button.disabled=true;try{const refund=b.payment_status==='RefundPending';const path=refund?`/api/cashier/payments/${b.payment_id}/refund`:`/api/cashier/bookings/${b.booking_id}/collect`;await api(path,{method:'POST',headers:{'Idempotency-Key':state.cashierKey},body:JSON.stringify(refund?{}:{amount_minor:b.amount_minor,receipt_reference:$('receipt-reference').value.trim()})});$('cashier-command-dialog').close();await loadCashier();await refresh();}catch(err){$('cashier-command-error').textContent=t(errorKey(err));}finally{button.disabled=false;}});
window.addEventListener('languagechange',()=>{if($('cashier-dialog').open&&state.session)loadCashier().catch(()=>{});});
start();
