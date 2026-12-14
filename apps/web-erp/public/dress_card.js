// dress_card.js - Little Princesses ERP Standalone Haute Couture Dress Card Engine
let currentDressData = null;

const _safeMediaUrl = (u, fb = '') => {
  const s = String(u || '').trim();
  return (/^(https?:\/\/|\/|static\/|logo\.svg$|data:image\/(png|jpe?g|webp|gif);base64,)/i.test(s) ? s : fb);
};

function getDressAuthHeaders() {
  const h = {};
  try {
    h['X-Tenant-ID'] = localStorage.getItem('lp_active_tenant_id') || 'TENANT-01';
    const tok = localStorage.getItem('erp_auth_token') || localStorage.getItem('lp_erp_token') || localStorage.getItem('erp_token');
    if (tok) h['Authorization'] = `Bearer ${tok}`;
  } catch (e) {}
  return h;
}

function getActiveBrand(apiBrand) {
  let cached = {};
  try { cached = JSON.parse(localStorage.getItem('erp_company_profile_v1') || '{}') || {}; } catch (e) {}
  const m = Object.assign({}, cached, apiBrand || {}), rawLogo = m.logo_url || m.logoUrl || '';
  return {
    name: m.company_name || m.name || 'Little Princesses',
    tagline: m.tagline || m.tradeName || 'دار أزياء وتفصيل فساتين الأميرات الراقية  عراقة التصميم وأناقة الطفولة',
    phone: m.phone || '', address: m.address || 'صنعاء - اليمن',
    logo_url: (!rawLogo || rawLogo === 'logo.png') ? '' : rawLogo
  };
}

function showLoadError(msg) {
  const el = document.getElementById('loadAlert');
  if (el) { el.textContent = msg || ''; el.style.display = msg ? 'block' : 'none'; }
}

async function fetchDressCardData(orderId) {
  let data = {};
  if (orderId) {
    try {
      const res = await fetch(`/api/orders/dress-card?id=${encodeURIComponent(orderId)}`, { headers: getDressAuthHeaders() });
      if (res.ok) {
        const json = await res.json();
        if (json.success) { data = json; showLoadError(''); } else showLoadError(json.error || 'تعذّر العثور على بيانات الطلب.');
      } else showLoadError(res.status === 401 ? 'يرجى تسجيل الدخول في النظام أولاً لمعاينة وثيقة الفستان.' : `تعذّر تحميل بيانات الطلب (${res.status}).`);
    } catch (e) { showLoadError('تعذّر الاتصال بالخادم لجلب بيانات الطلب.'); }
  }
  const brand = getActiveBrand(data.brand);
  const isRtw = !!data.is_ready_to_wear || String(data.order_no || orderId || '').toUpperCase().startsWith('POS-');
  return {
    order_no: data.order_no || orderId || '', order_date: data.order_date || new Date().toISOString().slice(0, 10),
    delivery_date: data.delivery_date || (isRtw ? 'تم الاستلام الفوري من المعرض' : 'حسب الموعد المعتمد'),
    delivery_status_label: data.delivery_status_label || (isRtw ? 'تم الشراء والاستلام الفوري من المعرض' : data.delivery_date || ''),
    is_ready_to_wear: isRtw, card_title: data.card_title || (isRtw ? 'وثيقة ملكية وضمان فستان جاهز' : 'وثيقة حجز وتفصيل فستان ملكي'),
    card_badge: data.card_badge || (isRtw ? 'شراء فوري وضمان أصلي' : 'حجز مؤكد ومقاسات معتمدة'),
    care_instructions: data.care_instructions || [], customer_name: data.customer_name || '', customer_phone: data.customer_phone || '',
    child_name: data.child_name || 'الأميرة', child_age: data.child_age || 'مقاس معتمد',
    product_name: data.product_name || '', product_image: data.product_image || '',
    fabric_type: data.fabric_type || 'أقمشة فاخرة خاصة', color: data.color || 'حسب الاختيار المعتمد',
    notes: data.notes || 'لا توجد ملاحظات إضافية', is_standard_age_sizing: isRtw ? true : !!data.is_standard_age_sizing,
    sizing_summary: data.sizing_summary || '',
    comfort_profile: (data.comfort_profile && data.comfort_profile.length) ? data.comfort_profile : ['بطانة قطن ناعم 100% لبشرة الأميرة', 'سحاب مخفي آمن'],
    unit: data.unit || 'سم', measurements: data.measurements || {},
    financials: data.financials || { total: 0, paid: 0, remaining: 0, currency: 'YER' },
    brand, verify_hash: data.verify_hash || 'LP-VERIFIED'
  };
}

function drawDressCardQR(canvasId, url) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || !url) return;
  const qrLib = window.LPQRCode?.toCanvas ? window.LPQRCode : window.LPQRCode?.default;
  if (qrLib && typeof qrLib.toCanvas === 'function') {
    qrLib.toCanvas(canvas, String(url), { width: 168, margin: 1, errorCorrectionLevel: 'M', color: { dark: '#3e103b', light: '#ffffff' } }, () => {});
  }
}

function updateDressCardDOM(d) {
  currentDressData = d; window.currentDressData = d;
  const setT = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
  setT('orderNo', d.order_no); setT('orderDate', d.order_date); setT('childName', d.child_name); setT('childAge', d.child_age);
  setT('motherName', d.customer_name); setT('motherPhone', d.customer_phone || ''); setT('productName', d.product_name);
  setT('fabricType', d.fabric_type); setT('dressColor', d.color); setT('orderNotes', d.notes); setT('orderStageBadge', d.card_badge);
  setT('brandName', d.brand.name); setT('brandTagline', d.brand.tagline); setT('brandPhone', d.brand.phone); setT('brandAddress', d.brand.address);

  const logoImg = document.getElementById('brandLogoImg'), logoFb = document.getElementById('brandLogoFallback');
  if (logoImg && logoFb) {
    const safeLogo = _safeMediaUrl(d.brand.logo_url, '');
    if (safeLogo) { logoImg.src = safeLogo; logoImg.style.display = 'block'; logoFb.style.display = 'none'; logoImg.onerror = () => { logoImg.style.display = 'none'; logoFb.style.display = 'block'; }; }
    else { logoImg.style.display = 'none'; logoFb.style.display = 'block'; }
  }
  const cBadges = document.getElementById('comfortBadges');
  if (cBadges) {
    cBadges.textContent = '';
    (d.comfort_profile || []).forEach((b) => { const sp = document.createElement('span'); sp.className = 'badge-pill'; sp.textContent = String(b); cBadges.appendChild(sp); });
  }
  const m = d.measurements || {}, mWrap = document.getElementById('measTableWrap');
  const ageBox = document.getElementById('ageBracketBox'), careBox = document.getElementById('rtwCareBox');
  if (d.is_ready_to_wear || d.is_standard_age_sizing) {
    if (mWrap) mWrap.style.display = 'none';
    if (ageBox) { ageBox.style.display = 'block'; setT('ageBracketTitle', d.sizing_summary || `المقاس المعتمد (${d.child_age})`); }
    if (careBox) {
      careBox.style.display = (d.is_ready_to_wear && d.care_instructions.length) ? 'block' : 'none';
      const ul = document.getElementById('rtwCareList');
      if (ul) { ul.textContent = ''; d.care_instructions.forEach((c) => { const li = document.createElement('li'); li.textContent = ` ${c}`; ul.appendChild(li); }); }
    }
    setT('measCardTitle', d.is_ready_to_wear ? 'المواصفات والضمان الملكي للفستان الجاهز' : 'المقاس والمواصفات المعتمدة للأميرة');
  } else {
    if (mWrap) mWrap.style.display = 'block'; if (ageBox) ageBox.style.display = 'none'; if (careBox) careBox.style.display = 'none';
    setT('measCardTitle', d.unit.includes('إنش') ? 'جدول المقاسات المعتمدة للأميرة (بالإنش)' : 'جدول المقاسات المعتمدة للأميرة (سم)');
  }
  setT('mLength', m.dress_length || ''); setT('mChest', m.chest || ''); setT('mWaist', m.waist || '');
  setT('mShoulder', m.shoulder || ''); setT('mSleeve', m.sleeve_length || '');
  if (m.notes) setT('mNotes', `ملاحظات المقاس: ${m.notes}`);

  const f = d.financials || {}, cur = f.currency || 'YER';
  setT('finTotal', Number(f.total || 0).toLocaleString('en-US')); setT('finPaid', Number(f.paid || 0).toLocaleString('en-US'));
  setT('finRem', Number(f.remaining || 0).toLocaleString('en-US')); setT('finCurr1', cur); setT('finCurr2', cur); setT('finCurr3', cur);
  setT('deliveryLabel', d.is_ready_to_wear ? 'حالة الشراء والاستلام' : 'موعد التسليم والاستلام المعتمد');
  setT('deliveryDate', d.is_ready_to_wear ? d.delivery_status_label : d.delivery_date);
  setT('stampDate', d.order_date); setT('verifyHash', d.verify_hash);

  const imgEl = document.getElementById('dressPhotoImg'), fbEl = document.getElementById('dressPhotoFallback');
  if (imgEl && fbEl) {
    const safeImg = _safeMediaUrl(d.product_image, '');
    if (safeImg) { imgEl.src = safeImg; imgEl.style.display = 'block'; fbEl.style.display = 'none'; }
    else { imgEl.style.display = 'none'; fbEl.style.display = 'block'; }
  }
  drawDressCardQR('dressQR', `${window.location.origin}/track.html?order=${encodeURIComponent(d.order_no)}`);
}

function renderDressCardToCanvas(data) {
  const d = data || currentDressData || {}, f = d.financials || {}, cur = f.currency || 'YER';
  const c = document.createElement('canvas'); c.width = 1200; c.height = 800;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#fffdf9'; ctx.fillRect(0, 0, 1200, 800);
  const topG = ctx.createLinearGradient(0, 0, 1200, 0);
  topG.addColorStop(0, '#5b1b4e'); topG.addColorStop(0.5, '#c49a45'); topG.addColorStop(1, '#5b1b4e');
  ctx.fillStyle = topG; ctx.fillRect(18, 18, 1164, 8);
  ctx.strokeStyle = '#c49a45'; ctx.lineWidth = 3; ctx.strokeRect(18, 18, 1164, 764);
  ctx.strokeStyle = 'rgba(196,154,69,0.35)'; ctx.lineWidth = 1.5; ctx.strokeRect(28, 30, 1144, 742);

  ctx.textAlign = 'right'; ctx.fillStyle = '#230d24'; ctx.font = '900 32px Tajawal, Cairo, Tahoma'; ctx.fillText(d.brand?.name || 'Little Princesses', 1110, 82);
  ctx.fillStyle = '#a37c2d'; ctx.font = '700 15px Tajawal, Cairo, Tahoma'; ctx.fillText(d.brand?.tagline || '', 1110, 110);
  ctx.fillStyle = '#6e626c'; ctx.font = '600 13px Tajawal, Cairo, Tahoma'; ctx.fillText(`هاتف: ${d.brand?.phone || ''}      العنوان: ${d.brand?.address || ''}`, 1110, 136);

  ctx.textAlign = 'left'; ctx.fillStyle = '#5b1b4e'; ctx.fillRect(84, 56, 275, 36);
  ctx.fillStyle = '#fff'; ctx.font = 'bold 14px Tajawal, Cairo, Tahoma'; ctx.fillText(d.card_badge || 'وثيقة حجز معتمدة', 100, 80);
  ctx.fillStyle = '#1d181c'; ctx.font = 'bold 14px Consolas, monospace'; ctx.fillText(`Order: ${d.order_no || ''}`, 84, 116); ctx.fillText(`Date: ${d.order_date || ''}`, 84, 138);

  const rib = ctx.createLinearGradient(84, 166, 1116, 240); rib.addColorStop(0, '#3e103b'); rib.addColorStop(0.5, '#5f1c54'); rib.addColorStop(1, '#2c0b2a');
  ctx.fillStyle = rib; ctx.fillRect(84, 166, 1032, 74); ctx.strokeStyle = '#c49a45'; ctx.lineWidth = 1.5; ctx.strokeRect(84, 166, 1032, 74);
  ctx.textAlign = 'right'; ctx.fillStyle = '#e9c7e4'; ctx.font = '600 12px Tajawal, Tahoma'; ctx.fillText('الأميرة صاحبة الفستان', 1094, 192);
  ctx.fillStyle = '#fff'; ctx.font = '900 22px Tajawal, Tahoma'; ctx.fillText(`${d.child_name || ''}  (${d.child_age || ''})`, 1094, 224);
  ctx.textAlign = 'left'; ctx.fillStyle = '#e9c7e4'; ctx.font = '600 12px Tajawal, Tahoma'; ctx.fillText('والدة الأميرة / العميل', 106, 192);
  ctx.fillStyle = '#fff'; ctx.font = '800 19px Tajawal, Tahoma'; ctx.fillText(`${d.customer_name || ''}   ${d.customer_phone || ''}`, 106, 224);

  ctx.fillStyle = '#faf6ee'; ctx.fillRect(84, 260, 1032, 110); ctx.strokeStyle = '#ece3d2'; ctx.strokeRect(84, 260, 1032, 110);
  ctx.textAlign = 'right'; ctx.fillStyle = '#5b1b4e'; ctx.font = '800 18px Tajawal, Tahoma'; ctx.fillText(`الموديل المعتمد: ${d.product_name || ''}`, 1094, 294);
  ctx.fillStyle = '#332b31'; ctx.font = '600 15px Tajawal, Tahoma';
  ctx.fillText(`الأقمشة: ${d.fabric_type || ''}      اللون: ${d.color || ''}`, 1094, 326);
  ctx.fillText(`المقاس: ${d.sizing_summary || 'مقاسات مخصصة معتمدة'}      التسليم: ${d.delivery_date || ''}`, 1094, 354);

  ctx.fillStyle = '#200d24'; ctx.fillRect(84, 392, 1032, 96); ctx.strokeStyle = '#c49a45'; ctx.lineWidth = 2; ctx.strokeRect(84, 392, 1032, 96);
  ctx.textAlign = 'center'; ctx.fillStyle = '#d7ccd8'; ctx.font = '700 13px Tajawal, Tahoma';
  ctx.fillText('المبلغ الإجمالي', 940, 424); ctx.fillText('المسدد (العربون)', 600, 424); ctx.fillText('المتبقي عند الاستلام', 260, 424);
  ctx.font = '900 25px Consolas, Tahoma';
  ctx.fillStyle = '#fff'; ctx.fillText(`${Number(f.total || 0).toLocaleString('en-US')} ${cur}`, 940, 462);
  ctx.fillStyle = '#34d399'; ctx.fillText(`${Number(f.paid || 0).toLocaleString('en-US')} ${cur}`, 600, 462);
  ctx.fillStyle = '#f7df9c'; ctx.fillText(`${Number(f.remaining || 0).toLocaleString('en-US')} ${cur}`, 260, 462);

  const qrSrc = document.getElementById('dressQR');
  if (qrSrc && qrSrc.width > 0) { ctx.fillStyle = '#fff'; ctx.fillRect(974, 526, 124, 124); ctx.strokeStyle = '#eadbc0'; ctx.strokeRect(974, 526, 124, 124); ctx.drawImage(qrSrc, 980, 532, 112, 112); }
  ctx.fillStyle = '#6e626c'; ctx.font = 'bold 12px Consolas, monospace'; ctx.fillText(d.verify_hash || '', 1036, 672);
  ctx.font = '700 14px Tajawal, Tahoma'; ctx.fillText('توقيع مسؤولة القياس والتصميم', 690, 566); ctx.fillText('موافقة والدة الأميرة', 400, 566);
  ctx.strokeStyle = '#b9ab99'; ctx.setLineDash([5, 5]); ctx.beginPath(); ctx.moveTo(600, 622); ctx.lineTo(780, 622); ctx.moveTo(310, 622); ctx.lineTo(490, 622); ctx.stroke(); ctx.setLineDash([]);
  ctx.fillStyle = '#8f857b'; ctx.font = '600 13px Tajawal, Tahoma'; ctx.fillText(`وثيقة حجز وتفصيل رسمية معتمدة  ${d.brand?.name || 'Little Princesses'}`, 600, 742);
  return c;
}

function downloadDressCardImage() {
  const link = document.createElement('a'); link.download = `dress_card_${currentDressData?.order_no || 'ORD'}.png`;
  link.href = renderDressCardToCanvas().toDataURL('image/png'); link.click();
}

async function copyDressCardImage() {
  renderDressCardToCanvas().toBlob(async (blob) => {
    try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]); alert('تم نسخ صورة كرت الفستان الفاخر إلى الحافظة بنجاح.'); }
    catch (e) { downloadDressCardImage(); }
  });
}

function shareDressCardWhatsApp() {
  const d = currentDressData || {}, f = d.financials || {}, cur = f.currency || 'YER';
  const trackUrl = `${window.location.origin}/track.html?order=${encodeURIComponent(d.order_no || '')}`;
  const msg = `*${d.brand?.name || 'Little Princesses'}*
مرحباً *${d.customer_name}*،
تم اعتماد *${d.card_title}* للأميرة *${d.child_name}*

رقم الطلب: ${d.order_no}
الموديل: ${d.product_name}
الموعد المعتمد: ${d.delivery_date}
الإجمالي: ${Number(f.total || 0).toLocaleString('en-US')} ${cur} | المسدد: ${Number(f.paid || 0).toLocaleString('en-US')} ${cur} | المتبقي: ${Number(f.remaining || 0).toLocaleString('en-US')} ${cur}

وثيقة الفستان:
${window.location.href}
تتبع الفستان:
${trackUrl}`;
  let p = String(d.customer_phone || '').replace(/\D/g, '');
  if (p.startsWith('0')) p = '967' + p.slice(1);
  else if (p && !p.startsWith('967') && !p.startsWith('966')) p = '967' + p;
  window.open(p ? `https://wa.me/${p}?text=${encodeURIComponent(msg)}` : `https://wa.me/?text=${encodeURIComponent(msg)}`, '_blank');
}

window.addEventListener('DOMContentLoaded', async () => {
  const params = new URLSearchParams(window.location.search);
  const orderId = params.get('order') || params.get('id') || params.get('order_no') || '';
  updateDressCardDOM(await fetchDressCardData(orderId));
});
