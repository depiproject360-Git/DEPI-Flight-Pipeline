'use strict';
let checkoutSession, checkoutPayment;
const checkoutLabels={Pending:'بانتظار الدفع',Paid:'مدفوع تجريبيًا',Failed:'الدفع لم ينجح',RefundPending:'بانتظار الاسترداد التجريبي',Cancelled:'الدفع ملغي',Refunded:'تم الاسترداد التجريبي',Expired:'انتهت مهلة الدفع'};
const el=id=>document.getElementById(id);
async function request(path,options={}){
  const r=await fetch(path,{credentials:'same-origin',signal:AbortSignal.timeout(15000),...options,headers:{'Content-Type':'application/json','X-Portal-Request':'1','X-CSRF-Token':checkoutSession?.csrf_token||''}});
  const data=await r.json();if(!r.ok)throw Error(data.error||'الخدمة غير متاحة');return data;
}
function renderCheckout(){
  if(!checkoutPayment)return;
  el('checkout-amount').textContent=`${(checkoutPayment.amount_minor/100).toLocaleString(locale(),{minimumFractionDigits:2})} ${checkoutPayment.currency}`;
  el('checkout-reference').textContent=`${t('رقم الحجز')}: ${checkoutPayment.booking_id}`;
  const expired=Date.parse(checkoutPayment.expires_at)<=Date.now();
  el('checkout-state').textContent=t(checkoutLabels[expired&&checkoutPayment.state==='Pending'?'Expired':checkoutPayment.state]||checkoutPayment.state);
  const disabled=expired||checkoutPayment.state!=='Pending';
  el('simulate-paid').disabled=disabled;el('simulate-failed').disabled=disabled;
}
async function simulate(outcome){
  el('simulate-paid').disabled=true;el('simulate-failed').disabled=true;el('checkout-error').textContent='';
  try{await request(`/api/payments/${checkoutPayment.payment_id}/simulate`,{method:'POST',body:JSON.stringify({outcome})});checkoutPayment=await request(`/api/payments/${checkoutPayment.payment_id}`);renderCheckout();}
  catch(e){el('checkout-error').textContent=t(e.message);renderCheckout();}
}
el('simulate-paid').addEventListener('click',()=>simulate('Paid'));
el('simulate-failed').addEventListener('click',()=>simulate('Failed'));
window.addEventListener('languagechange',renderCheckout);
(async()=>{try{checkoutSession=await request('/api/session');checkoutPayment=await request('/api/payments/'+location.pathname.split('/').pop());renderCheckout();setInterval(renderCheckout,1000);}catch(e){el('checkout-error').textContent=t(e.message);}})();
