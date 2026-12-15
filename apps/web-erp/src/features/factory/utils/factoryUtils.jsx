import React from 'react';
import { getLocalTodayIso } from '../../../config/constants.js';

const FACTORY_STAGES = [
  'القص والتحضير ✂️',
  'مرحلة الخياطة 🪡',
  'التطريز والشك ✨',
  'الفحص والتشطيب النهائي 🔍',
  'جاهز للتسليم 📦'
];

// احتساب نسبة الإنجاز تناسبياً بناءً على عدد المراحل المنجزة فعلياً (تبدأ من 0% وتكتمل عند 100%)
const STAGE_PROGRESS = {
  'القص والتحضير ✂️': 0,
  'مرحلة الخياطة 🪡': 25,
  'التطريز والشك ✨': 50,
  'الفحص والتشطيب النهائي 🔍': 75,
  'جاهز للتسليم 📦': 100
};

const calculateDynamicProgress = (stage) => {
  if (STAGE_PROGRESS[stage] !== undefined) return STAGE_PROGRESS[stage];
  const idx = FACTORY_STAGES.indexOf(stage);
  if (idx <= 0) return 0;
  if (idx >= FACTORY_STAGES.length - 1 || stage === 'جاهز للتسليم 📦' || stage === 'تم التسليم ✅') return 100;
  return Math.round((idx / (FACTORY_STAGES.length - 1)) * 100);
};

const _utcYmd = (ms) => { const d = new Date(ms); return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}`; };
const _parseYmdUtcMs = (s) => {
  const m = String(s || '').match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (m) return Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  const d = new Date(s), base = Number.isNaN(d.getTime()) ? new Date() : d;
  return Date.UTC(base.getFullYear(), base.getMonth(), base.getDate());
};
const addDays = (dateStr, days) => (dateStr ? _utcYmd(_parseYmdUtcMs(dateStr) + Number(days || 0) * 86400000) : '');

const autoDistributeMilestones = (startDateStr, dueDateStr) => {
  const todayIso = getLocalTodayIso();
  const startIso = startDateStr || todayIso, endIso = dueDateStr || startIso;
  const startMs = _parseYmdUtcMs(startIso), endMs = _parseYmdUtcMs(endIso);
  const actualEndMs = Math.max(startMs, endMs);
  const totalDays = Math.max(0, Math.round((actualEndMs - startMs) / 86400000));
  const actualEndIso = _utcYmd(actualEndMs);
  const isUrgent = totalDays <= 3;

  const formatDate = (days) => {
    const clamped = Math.max(0, Math.min(totalDays, days));
    const iso = _utcYmd(startMs + clamped * 86400000);
    return iso > actualEndIso ? actualEndIso : iso;
  };

  let dCut, dSew, dEmb, dFin, dPkg = actualEndIso;
  if (totalDays <= 1) {
    dCut = startIso; dSew = startIso; dEmb = startIso; dFin = actualEndIso;
  } else if (totalDays === 2) {
    dCut = startIso; dSew = formatDate(1); dEmb = formatDate(1); dFin = actualEndIso;
  } else if (totalDays === 3) {
    dCut = startIso; dSew = formatDate(1); dEmb = formatDate(2); dFin = formatDate(2);
  } else if (totalDays === 4) {
    dCut = startIso; dSew = formatDate(1); dEmb = formatDate(2); dFin = formatDate(3);
  } else {
    dCut = formatDate(Math.max(0, Math.round(totalDays * 0.20)));
    dSew = formatDate(Math.max(1, Math.round(totalDays * 0.50)));
    dEmb = formatDate(Math.max(2, Math.round(totalDays * 0.75)));
    dFin = formatDate(Math.max(3, Math.round(totalDays * 0.90)));
  }

  const clampCeil = (d) => (!d || d > actualEndIso ? actualEndIso : d);
  return {
    cutting: clampCeil(dCut), sewing: clampCeil(dSew),
    embroidery: clampCeil(dEmb), finishing: clampCeil(dFin),
    packaging: actualEndIso, isUrgent, totalDays
  };
};

const calculateMetersForModel = (productName, childName, customerName, products = [], customers = [], fabricInventory = []) => {
  const p = (products || []).find(prod => String(prod.id) === String(productName) || prod.name === productName || prod.model_name === productName || (productName && prod.model_name && productName.includes(prod.model_name)) || (productName && prod.name && productName.includes(prod.name)));
  const c = (customers || []).find(cust => (cust.name && cust.name === customerName) || (cust.customer_name && cust.customer_name === customerName));
  const m = c?.measurements?.find(meas => meas.child_name === childName) || c?.measurements?.[0];
  const ageBracket = m?.estimated_age || m?.age_bracket || '6-9Y';
  let dressLen = parseFloat(m?.dress_len || m?.dress_length || 0);
  if (m?.unit === 'إنش' || m?.unit === 'انش' || m?.unit === 'inch') dressLen = dressLen * 2.54;
  const derivedCode = dressLen > 0 ? (dressLen <= 55 ? '1-2Y' : (dressLen <= 75 ? '3-5Y' : (dressLen <= 95 ? '6-9Y' : (dressLen <= 115 ? '10-13Y' : 'M')))) : null;

  if (p && Array.isArray(p.bom) && p.bom.length > 0) {
    const firstBom = p.bom[0], br = firstBom.brackets || {};
    let meters = parseFloat(br[ageBracket] || (derivedCode ? br[derivedCode] : 0) || br['6-9Y'] || br['6-9 سنوات'] || firstBom.meters || 0);
    if (!meters) { for (const k of Object.keys(br)) { if (derivedCode && k.includes(derivedCode)) { meters = parseFloat(br[k]); break; } } }
    return { fabric: firstBom.fabric_name || firstBom.name || p.fabric_name || (fabricInventory[0]?.name || fabricInventory[0]?.item_name || 'تفتة تركي'), meters: meters || (derivedCode ? (dressLen <= 55 ? 2.0 : (dressLen <= 75 ? 2.5 : 3.0)) : 3.0) };
  }
  let estimatedM = 3.0;
  if (dressLen > 0) { if (dressLen <= 55) estimatedM = 2.0; else if (dressLen <= 75) estimatedM = 2.5; else if (dressLen <= 95) estimatedM = 3.5; else estimatedM = 4.5; }
  return { fabric: (p?.fabric_name || (fabricInventory.length > 0 ? (fabricInventory[0].name || fabricInventory[0].item_name) : 'تفتة تركي')), meters: estimatedM, unit: 'متر' };
};

const getDaysLeft = (dueDate) => {
  if (!dueDate) return '—';
  const diff = new Date(dueDate) - new Date(), days = Math.ceil(diff / (1000 * 60 * 60 * 24));
  if (days < 0) return <span className="text-rose-700 dark:text-rose-300 font-bold bg-rose-50 dark:bg-rose-950/50 px-2.5 py-0.5 rounded-full border border-rose-200 dark:border-rose-800/60">متأخر {-days} يوم ⚠️</span>;
  if (days === 0) return <span className="text-amber-700 dark:text-amber-300 font-bold bg-amber-50 dark:bg-amber-950/50 px-2.5 py-0.5 rounded-full border border-amber-200 dark:border-amber-800/60">التسليم اليوم! 🔥</span>;
  return <span className="text-teal-700 dark:text-teal-300 font-bold bg-sky-50 dark:bg-sky-950/50 px-2.5 py-0.5 rounded-full border border-sky-200 dark:border-sky-800/60">متبقي {days} يوم</span>;
};

const sendWhatsAppToTailor = (f) => {
  const phone = f.tailor_phone || '', orderNo = f.order_no || f.id, host = window.location.origin || 'http://localhost:5000', jobCardUrl = `${host}/job_card.html?id=${encodeURIComponent(orderNo)}`;
  const text = `👑 *ليتل برنسيس للأزياء الفاخرة* 👑\nالسلام عليكم يا ${f.tailor || 'معلم'}، تم إسناد أمر تشغيل جديد إليك بالورشة:\n📋 *رقم أمر التشغيل:* ${orderNo}\n👗 *الموديل:* ${f.product || f.product_name}\n🏷️ *المقاس:* ${f.size_code || 'حسب المواصفات'}\n💰 *أجر القطعة:* ${f.tailor_wage || 500} ر.ي\n⏱️ *موعد الإنجاز:* ${f.due_date || 'محدد في الكرت'}\n\n📲 *رابط بطاقة التشغيل والمواصفات الفنية للجوال:*\n${jobCardUrl}\n\nيرجى فتح الرابط لمراجعة الباترون والضغط على (أتممت عملي) فور الانتهاء لاعتماد الجودة وصرف العمولة ✂️✨`;
  const cleanPhone = String(phone).replace(/[^0-9]/g, ''), waUrl = cleanPhone ? `https://wa.me/${cleanPhone}?text=${encodeURIComponent(text)}` : `https://api.whatsapp.com/send?text=${encodeURIComponent(text)}`;
  window.open(waUrl, '_blank');
};

const sendWhatsAppDeliveryGreeting = (data, deliveryModalData, deliveryForm, customers = []) => {
  const cName = data?.customer_name || deliveryModalData?.customer_name || deliveryModalData?.customer || 'العميل الكريم', chName = data?.child_name || deliveryModalData?.child_name || 'الأميرة', pName = data?.product_name || deliveryModalData?.product || 'فستان الأميرات الفاخر', orderNo = data?.order_no || deliveryModalData?.order_no || deliveryModalData?.id, paidAmt = parseFloat(deliveryForm?.amount_collected || 0);
  const msg = `👑 *ليتل برنسيس للأزياء الفاخرة* 👑\n\nألف مبارك استلام الفستان الملكي لأميرتنا الجميلة *${chName}*! 🌸✨\n\n👗 *الموديل:* ${pName}\n📋 *رقم الطلب:* ${orderNo}\n${paidAmt > 0 ? `💰 *المبلغ المحصل عند التسليم:* ${paidAmt.toLocaleString()} ر.ي\n` : ''}✅ *حالة الطلب:* تم التسليم بالكامل وبأعلى معايير الجودة الملكية.\n\nنتمنى لأميرتنا الصغيرة إطلالة ساحرة تملأ قلوبكم بهجة وسعادة! نسعد دائماً بخدمتكم وتجدد لقائكم معنا 💖👑`;
  const cust = (customers || []).find(c => (c.name && cName.includes(c.name)) || (cName && c.name && cName.includes(c.name))), phone = (cust?.phone || cust?.['رقم الهاتف'] || '').replace(/[^0-9]/g, '');
  const waUrl = phone ? `https://api.whatsapp.com/send?phone=${phone.startsWith('0') ? '967' + phone.substring(1) : (phone.startsWith('967') ? phone : '967' + phone)}&text=${encodeURIComponent(msg)}` : `https://api.whatsapp.com/send?text=${encodeURIComponent(msg)}`;
  window.open(waUrl, '_blank');
};

const preparePrintData = (f, orders = [], customers = [], products = []) => {
  const ord = (orders || []).find(o => o.order_no === f.order_no || o.id === f.order_no) || { order_no: f.order_no, customer_name: f.customer || f.customer_name, product_name: f.product || f.product_name, child_name: f.child_name, delivery_date: f.due_date, qty: f.quantity || 1, quantity: f.quantity || 1 };
  const targetCust = (ord.customer_name || f.customer || f.customer_name || '').trim();
  const c = (customers || []).find(cust => { const cName = (cust.name || cust.customer_name || '').trim(); return cName === targetCust || targetCust.includes(cName) || (cName && cName.length > 3 && targetCust.includes(cName)); });
  const targetChild = (ord.child_name && ord.child_name !== targetCust) ? ord.child_name : (f.child_name && f.child_name !== targetCust ? f.child_name : '');
  const childMeas = (targetChild && c?.measurements?.find(m => m.child_name === targetChild)) || c?.measurements?.find(m => m.child_name && m.child_name !== targetCust) || c?.measurements?.[0];
  const resolvedChildName = targetChild || childMeas?.child_name || ord.child_name || f.child_name || '';
  const targetProdName = (ord.product_name || f.product || f.product_name || '').trim(), targetProdId = ord.product_id || f.product_id;
  const prod = (products || []).find(p => (targetProdId && (String(p.id) === String(targetProdId) || String(p.product_id) === String(targetProdId))) || p.name === targetProdName || p.model_name === targetProdName || (targetProdName && p.name && targetProdName.includes(p.name)) || (targetProdName && p.model_name && targetProdName.includes(p.model_name)));
  return { order: { ...ord, child_name: resolvedChildName, product_name: ord.product_name || f.product || f.product_name, product_id: targetProdId || prod?.id, qty: f.quantity || ord.qty || ord.quantity || 1, quantity: f.quantity || ord.quantity || ord.qty || 1 }, customer: c, measurements: childMeas, product: prod, products: products };
};

const getBespokeOrdersList = (orders = [], customers = [], products = []) => {
  const result = [], seen = new Set(), customerOrderMap = new Map();
  (orders || []).forEach(o => {
    if (!o) return;
    const num = o.order_no || o.id, cid = String(o.customer_id || '');
    if (!num) return;
    const cust = (customers || []).find(c => (cid && String(c.id || c.customer_id) === cid) || (c.name && o.customer_name && (c.name === o.customer_name || c.name.includes(o.customer_name) || o.customer_name.includes(c.name))));
    const cName = o.customer_name || cust?.name || cust?.customer_name || '';
    if (cName.includes('تجربة') || cName === 'Test Cust') return;
    const ch = o.child_name || cust?.children?.[0]?.child_name || cust?.measurements?.[0]?.child_name || '';
    const pName = o.product_name || o.product || cust?.measurements?.[0]?.selected_model || cust?.measurements?.[0]?.model_name || '';
    const matchedProd = (products || []).find(p => (o.product_id && String(p.id) === String(o.product_id)) || p.model_name === pName || p.name === pName || (pName && ((p.model_name && pName.includes(p.model_name)) || (p.name && pName.includes(p.name)))));
    const custMeas = cust?.measurements?.find(m => m.child_name === ch) || cust?.measurements?.[0] || {};
    const meas = o.measurements || o.measurements_spec || custMeas, measNotes = o.measurement_notes || meas?.notes || custMeas?.notes || (o.notes && o.notes.includes('تنبيه') ? o.notes : '');
    const tot = parseFloat(o.total_amount ?? o.total ?? o.grand_total ?? o.price ?? 0), pd = parseFloat(o.paid_amount ?? o.deposit_amount ?? o.paid ?? o.deposit ?? o.advance_paid ?? 0), rem = parseFloat(o.remaining_amount ?? Math.max(0, tot - pd)), code = o.order_no || o.id || 'ORD';
    seen.add(String(num)); seen.add(String(o.id));
    if (cid) { seen.add(cid); customerOrderMap.set(cid, o); }
    if (cName) { seen.add(cName.trim().toLowerCase()); customerOrderMap.set(cName.trim().toLowerCase(), o); }
    result.push({ ...o, id: o.id || num, order_no: num, order_id: o.id || num, display_code: code, customer_id: cid, customer_name: cName, customer: cName, child_name: ch, product_name: pName, product: pName, product_id: o.product_id || matchedProd?.id || '', delivery_date: o.delivery_date || o.due_date || (cust?.delivery_date || ''), due_date: o.delivery_date || o.due_date || '', delivery_fee: parseFloat(o.delivery_fee ?? 0), delivery_payment_mode: o.delivery_payment_mode || 'DIRECT_TO_COURIER', measurements_spec: { ...meas, notes: measNotes }, notes: o.notes || measNotes, measurement_notes: measNotes, image_url: o.image_url || o.prod_image_url || matchedProd?.image_url || '', total_amount: tot, paid_amount: pd, remaining_amount: rem, currency: o.currency || cust?.ledger?.currency || 'YER' });
  });

  (customers || []).forEach(c => {
    if (!c) return;
    const cid = String(c.id || c.customer_id || ''), cName = String(c.name || c.customer_name || '').trim(), norm = cName.toLowerCase();
    const matchedOrd = customerOrderMap.get(cid) || customerOrderMap.get(norm) || (orders || []).find(o => (o.customer_id && String(o.customer_id) === cid) || (o.customer_name && (o.customer_name === cName || o.customer_name.includes(cName) || cName.includes(o.customer_name))));
    if (matchedOrd || !cName || cName.includes('تجربة') || cName === 'Test Cust' || seen.has(cid) || seen.has(norm)) return;
    const measList = Array.isArray(c.measurements) && c.measurements.length > 0 ? c.measurements : null;
    if (measList) {
      measList.forEach(m => {
        const num = m.order_no;
        if (!num || !String(num).startsWith('ORD-') || seen.has(String(num))) return;
        seen.add(String(num));
        const ch = m.child_name || c.child_name || c.children?.[0]?.child_name || '', pName = m.selected_model || m.model_name || m.profile_name || '';
        const matchedProd = (products || []).find(p => (m.product_id && String(p.id) === String(m.product_id)) || p.model_name === pName || p.name === pName);
        const tot = parseFloat(m.total_price || m.price || c.ledger?.total_sales || c.total_amount || 0), pd = parseFloat(c.ledger?.deposit || c.ledger?.total_paid || c.deposit_amount || c.paid_amount || 0), mNotes = m.notes || m.sewing_notes || '';
        result.push({ id: num, order_no: num, order_id: num, display_code: num, customer_id: cid, customer_name: cName, customer: cName, child_name: ch, product_name: pName, product: pName, product_id: m.product_id || matchedProd?.id || '', delivery_date: m.delivery_date || c.delivery_date || '', due_date: m.delivery_date || c.delivery_date || '', delivery_fee: 0, delivery_payment_mode: 'DIRECT_TO_COURIER', measurements_spec: { ...m, notes: mNotes }, notes: mNotes, measurement_notes: mNotes, image_url: m.image_url || matchedProd?.image_url || '', total_amount: tot, paid_amount: pd, remaining_amount: Math.max(0, tot - pd), currency: m.currency || c.ledger?.currency || 'YER' });
      });
    }
  });
  return result;
};

// فلترة أوامر لوحة التتبع الحية للورشة وفقاً للبحث والمرحلة
const filterRealFactoryOrders = (factory = [], customers = [], orders = [], search = '', stageFilter = 'الكل') => {
  const list = Array.isArray(factory) ? factory : [], searchStr = (search || '').toLowerCase().trim();
  const norm = (s) => String(s || '').replace(/[\u{1F300}-\u{1F9FF}\s]/gu, '').toLowerCase();

  return list.filter(f => {
    if (!f) return false;
    const st = String(f?.status || f?.production_status || '').toLowerCase();
    const sg = String(f?.stage || '');
    const isDelivered = st.includes('deliver') || st.includes('مسلم') || sg.includes('تم التسليم') || sg.includes('مسلّم');
    if (isDelivered) return false;

    const fCustId = String(f.customer_id || '').toLowerCase().trim();
    const fCustName = String(f.customer || f.customer_name || f.client || f.client?.name || '').toLowerCase().trim();
    const fOrderNo = String(f.order_no || f.id || '').toLowerCase().trim();

    if (!fCustName && !fCustId && !fOrderNo && !f.product && !f.product_name) return false;

    const matchSearch = !searchStr ||
      fOrderNo.includes(searchStr) ||
      fCustName.includes(searchStr) ||
      String(f?.child_name || '').toLowerCase().includes(searchStr) ||
      String(f?.product || f?.product_name || '').toLowerCase().includes(searchStr) ||
      String(f?.tailor || f?.tailor_name || '').toLowerCase().includes(searchStr);

    const matchStage = stageFilter === 'الكل'
      ? true
      : (f?.stage === stageFilter || norm(f?.stage) === norm(stageFilter) || (norm(f?.stage) && norm(stageFilter).includes(norm(f?.stage))));

    return matchSearch && matchStage;
  });
};

export const FactoryUtils = {
  FACTORY_STAGES, STAGE_PROGRESS, calculateDynamicProgress, filterRealFactoryOrders,
  addDays, autoDistributeMilestones, calculateMetersForModel, getDaysLeft,
  sendWhatsAppToTailor, sendWhatsAppDeliveryGreeting, preparePrintData, getBespokeOrdersList
};

export default FactoryUtils;
