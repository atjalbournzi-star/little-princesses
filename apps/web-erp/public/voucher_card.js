// voucher_card.js - Little Princesses ERP Royal Visual Voucher Engine (Offline QR + Auth)
let currentVoucher = null, brandSettings = null;

function getVoucherAuthHeaders() {
  const h = {};
  try {
    h['X-Tenant-ID'] = localStorage.getItem('lp_active_tenant_id') || 'TENANT-01';
    const tok = localStorage.getItem('erp_auth_token') || localStorage.getItem('lp_erp_token') || localStorage.getItem('erp_token');
    if (tok) h['Authorization'] = `Bearer ${tok}`;
  } catch (e) {}
  return h;
}

function getLocalBrandFallback() {
  try { return JSON.parse(localStorage.getItem('erp_company_profile_v1') || '{}') || {}; } catch (e) { return {}; }
}

function makeShortVerifyHash(seed) {
  let h1 = 0x811c9dc5, h2 = 0x9e3779b9;
  for (let i = 0; i < seed.length; i++) {
    const ch = seed.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 0x01000193) >>> 0;
    h2 = Math.imul(h2 ^ (ch + i), 0x85ebca6b) >>> 0;
  }
  return `LP-${h1.toString(16).padStart(8, '0').toUpperCase()}${h2.toString(16).slice(0, 4).toUpperCase()}`;
}

async function fetchBrandSettings() {
  if (brandSettings) return brandSettings;
  const cached = getLocalBrandFallback();
  try {
    const res = await fetch('/api/settings', { headers: getVoucherAuthHeaders() });
    if (res.ok) {
      const d = await res.json();
      const comp = d.company || d.settings?.company || d.data?.company;
      if (comp) return (brandSettings = Object.assign({}, cached, comp));
    }
  } catch (e) { console.warn('Settings fallback:', e); }
  return (brandSettings = cached);
}

async function fetchVoucherData(voucherId) {
  let v = {};
  if (voucherId) {
    try {
      const res = await fetch(`/api/vouchers/card-data?id=${encodeURIComponent(voucherId)}`, { headers: getVoucherAuthHeaders() });
      if (res.ok) { const d = await res.json(); if (d.success) v = d; }
    } catch (e) { console.warn('Voucher fallback:', e); }
  }
  const s = await fetchBrandSettings(), isReceipt = v.is_receipt !== false;
  const fmtAmt = String(v.formatted_amount || '0').replace(/\.00$/, '');
  const curr = v.currency || 'YER';
  const currLbl = v.currency_label || (curr === 'SAR' ? 'ريال سعودي' : curr === 'USD' ? 'دولار أمريكي' : 'ريال يمني');
  const vNo = v.voucher_no || voucherId || '';
  const dateStr = String(v.date || new Date().toISOString().slice(0, 10)).slice(0, 16);
  const vHash = v.verify_hash || makeShortVerifyHash(`${vNo}|${fmtAmt}|${curr}|${dateStr}`);
  return {
    voucher_no: vNo, voucher_type: v.voucher_type || (isReceipt ? 'سند قبض' : 'سند صرف'), is_receipt: isReceipt,
    badge_label: v.badge_label || (isReceipt ? 'سند مالي معتمد  سند قبض' : 'سند مالي معتمد  سند صرف'),
    badge_color: isReceipt ? '#047857' : '#9f1239', badge_bg: isReceipt ? '#ecfdf5' : '#fff1f2',
    party_title: v.party_title || (isReceipt ? 'المقبوض منه' : 'المدفوع لأمره'), party_name: v.party_name || '',
    formatted_amount: fmtAmt, currency: curr, currency_label: currLbl,
    written_amount: v.written_amount || (fmtAmt !== '0' ? `مبلغ وقدره ${fmtAmt} ${currLbl} فقط لا غير` : 'فقط صفر لا غير'),
    pay_method: v.pay_method || 'نقد (كاش)', transfer_no: v.transfer_no || '', date: dateStr,
    notes: v.notes || 'تسديد دفعة حساب وفق الأصول المالية',
    brand_name: s.company_name || s.name || v.brand_name || 'Little Princesses',
    brand_subtitle: s.tagline || v.brand_subtitle || 'وثيقة مالية معتمدة عبر النظام المحاسبي الموحد',
    brand_phone: s.phone || v.brand_phone || '', brand_address: s.address || v.brand_address || 'صنعاء - اليمن',
    brand_tax: s.commercialRegister || s.commercial_register || v.brand_tax_id || '',
    brand_logo: s.logoUrl || s.logo_url || v.brand_logo || '', verify_hash: vHash,
    qr_url: `${window.location.origin}/voucher.html?id=${encodeURIComponent(vNo)}&v=${encodeURIComponent(vHash)}`
  };
}

function drawSimpleQR(canvasId, text) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || !text) return;
  const qrLib = window.LPQRCode?.toCanvas ? window.LPQRCode : window.LPQRCode?.default;
  if (qrLib && typeof qrLib.toCanvas === 'function') {
    qrLib.toCanvas(canvas, String(text), { width: 176, margin: 1, errorCorrectionLevel: 'M', color: { dark: '#1f0d24', light: '#ffffff' } }, () => {});
  }
}

function updateVoucherDOM(v) {
  currentVoucher = v;
  const setT = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
  setT('vNo', v.voucher_no); setT('vDate', v.date); setT('vPartyTitle', `${v.party_title.replace(/:$/, '')}:`);
  setT('vPartyName', v.party_name); setT('vAmount', v.formatted_amount); setT('vCurr', v.currency_label || v.currency);
  setT('vWrittenAmount', v.written_amount); setT('vPayMethod', v.pay_method); setT('vTransferNo', v.transfer_no);
  setT('vNotes', v.notes); setT('vHash', v.verify_hash); setT('vBrandName', v.brand_name);
  setT('vBrandSubtitle', v.brand_subtitle); setT('vBrandPhone', v.brand_phone);
  setT('vBrandAddress', v.brand_address); setT('vBrandTax', v.brand_tax);

  const imgEl = document.getElementById('vLogoImg'), defEl = document.getElementById('vLogoDefault');
  if (imgEl && defEl) {
    if (v.brand_logo && v.brand_logo !== 'logo.png') {
      imgEl.src = v.brand_logo; imgEl.style.display = 'block'; defEl.style.display = 'none';
      imgEl.onerror = () => { imgEl.style.display = 'none'; defEl.style.display = 'block'; };
    } else { imgEl.style.display = 'none'; defEl.style.display = 'block'; }
  }
  const badge = document.getElementById('vTypeBadge');
  if (badge) { badge.textContent = v.badge_label; badge.style.color = v.badge_color; badge.style.borderColor = v.badge_color; badge.style.backgroundColor = v.badge_bg; }
  const stamp = document.getElementById('officialStamp');
  if (stamp) {
    stamp.style.color = v.badge_color;
    setT('stampOrg', v.brand_name.length > 22 ? v.brand_name.slice(0, 20) + '..' : v.brand_name);
    setT('stampStatus', v.is_receipt ? 'قُــبِــضَ' : 'صُــرِفَ'); setT('stampDate', v.date.slice(0, 10));
  }
  drawSimpleQR('qrCanvas', v.qr_url);
}

function drawCanvasStamp(ctx, cx, cy, r, v) {
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(-8 * Math.PI / 180);
  const col = v.badge_color || '#047857'; ctx.strokeStyle = col; ctx.fillStyle = col;
  ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke();
  ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(0, 0, r - 6, 0, Math.PI * 2); ctx.stroke();
  ctx.textAlign = 'center'; ctx.font = 'bold 11px Cairo, Tahoma'; ctx.fillText((v.brand_name || 'Little Princesses').slice(0, 20), 0, -24);
  ctx.font = 'bold 20px Cairo, Tahoma'; ctx.fillText(v.is_receipt ? 'قُــبِــضَ' : 'صُــرِفَ', 0, 2);
  ctx.font = 'bold 10px Cairo, Tahoma'; ctx.fillText('قسم الرقابة المالية', 0, 20);
  ctx.font = 'bold 10px Consolas, monospace'; ctx.fillText((v.date || '').slice(0, 10), 0, 35);
  ctx.restore();
}

function renderVoucherToCanvas() {
  const c = document.createElement('canvas'); c.width = 1200; c.height = 780;
  const ctx = c.getContext('2d'), v = currentVoucher || {};
  ctx.fillStyle = '#fffdf9'; ctx.fillRect(0, 0, 1200, 780);
  const topG = ctx.createLinearGradient(0, 0, 1200, 0);
  topG.addColorStop(0, '#4a154b'); topG.addColorStop(0.5, '#c49a45'); topG.addColorStop(1, '#4a154b');
  ctx.fillStyle = topG; ctx.fillRect(18, 18, 1164, 8);
  ctx.strokeStyle = '#c49a45'; ctx.lineWidth = 3; ctx.strokeRect(18, 18, 1164, 744);
  ctx.strokeStyle = 'rgba(196,154,69,0.35)'; ctx.lineWidth = 1.5; ctx.strokeRect(28, 30, 1144, 722);

  ctx.textAlign = 'right'; ctx.fillStyle = '#1f0d24'; ctx.font = '900 32px Cairo, Tahoma'; ctx.fillText(v.brand_name || 'Little Princesses', 1110, 82);
  ctx.fillStyle = '#b48a37'; ctx.font = '700 15px Cairo, Tahoma'; ctx.fillText(v.brand_subtitle || '', 1110, 112);
  ctx.fillStyle = '#5c534c'; ctx.font = '600 13px Cairo, Tahoma';
  ctx.fillText(`هاتف: ${v.brand_phone || ''}      العنوان: ${v.brand_address || ''}      س.ت: ${v.brand_tax || ''}`, 1110, 140);

  ctx.textAlign = 'left'; ctx.fillStyle = v.badge_color || '#047857'; ctx.fillRect(88, 56, 285, 38);
  ctx.fillStyle = '#fff'; ctx.font = 'bold 15px Cairo, Tahoma'; ctx.fillText(v.badge_label || 'سند مالي معتمد', 104, 81);
  ctx.fillStyle = '#3f3833'; ctx.font = 'bold 14px Consolas, monospace';
  ctx.fillText(`No: ${v.voucher_no || ''}`, 88, 118); ctx.fillText(`Date: ${v.date || ''}`, 88, 140);

  ctx.fillStyle = '#faf6ee'; ctx.fillRect(88, 174, 1024, 56); ctx.fillStyle = '#c49a45'; ctx.fillRect(1106, 174, 6, 56);
  ctx.textAlign = 'right'; ctx.fillStyle = '#6b625b'; ctx.font = '700 15px Cairo, Tahoma'; ctx.fillText(`${v.party_title || 'المقبوض منه'}:`, 1090, 208);
  ctx.fillStyle = '#1f0d24'; ctx.font = '900 22px Cairo, Tahoma'; ctx.fillText(v.party_name || '', 930, 208);

  const boxG = ctx.createLinearGradient(88, 248, 1112, 362); boxG.addColorStop(0, '#2a1030'); boxG.addColorStop(1, '#160b1c');
  ctx.fillStyle = boxG; ctx.fillRect(88, 248, 1024, 114); ctx.strokeStyle = '#c49a45'; ctx.lineWidth = 2; ctx.strokeRect(88, 248, 1024, 114);
  ctx.textAlign = 'center'; ctx.fillStyle = '#f7df9c'; ctx.font = '900 38px Consolas, Tahoma'; ctx.fillText(`${v.formatted_amount || '0'}  ${v.currency_label || ''}`, 600, 302);
  ctx.fillStyle = '#f1ece4'; ctx.font = '700 16px Cairo, Tahoma'; ctx.fillText(v.written_amount || '', 600, 342);

  ctx.textAlign = 'right'; ctx.fillStyle = '#1c1917'; ctx.font = '700 17px Cairo, Tahoma';
  ctx.fillText(`طريقة الدفع: ${v.pay_method || ''}    |    المرجع: ${v.transfer_no || ''}`, 1110, 405);
  ctx.fillStyle = '#5c534c'; ctx.font = '700 16px Cairo, Tahoma'; ctx.fillText(`البيان: ${v.notes || ''}`, 1110, 442);
  ctx.strokeStyle = '#ece3d2'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(88, 480); ctx.lineTo(1112, 480); ctx.stroke();

  ctx.textAlign = 'center'; ctx.fillStyle = '#6b625b'; ctx.font = '700 15px Cairo, Tahoma'; ctx.fillText('توقيع المحاسب / أمين الصندوق', 960, 526);
  ctx.strokeStyle = '#b9ab99'; ctx.setLineDash([5, 5]); ctx.beginPath(); ctx.moveTo(860, 586); ctx.lineTo(1060, 586); ctx.stroke(); ctx.setLineDash([]);
  drawCanvasStamp(ctx, 600, 578, 64, v);

  const qrSrc = document.getElementById('qrCanvas');
  if (qrSrc && qrSrc.width > 0) {
    ctx.fillStyle = '#fff'; ctx.fillRect(156, 512, 116, 116);
    ctx.strokeStyle = '#e8d9b5'; ctx.lineWidth = 1.5; ctx.strokeRect(156, 512, 116, 116);
    ctx.drawImage(qrSrc, 162, 518, 104, 104);
  }
  ctx.fillStyle = '#6b625b'; ctx.font = 'bold 12px Consolas, monospace'; ctx.fillText(v.verify_hash || '', 214, 648);
  ctx.font = '600 12.5px Cairo, Tahoma'; ctx.fillStyle = '#8f857b';
  ctx.fillText('وثيقة مالية إلكترونية معتمدة محاسبياً  موثقة برمز تحقق رقمي وغير قابلة للتعديل', 600, 724);
  return c;
}

function downloadVoucherImage() {
  const link = document.createElement('a'); link.download = `voucher_${currentVoucher?.voucher_no || 'ERP'}.png`;
  link.href = renderVoucherToCanvas().toDataURL('image/png'); link.click();
}

async function copyVoucherImage() {
  renderVoucherToCanvas().toBlob(async (blob) => {
    try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]); alert('تم نسخ صورة السند الرسمي المعتمد إلى الحافظة بنجاح.'); }
    catch (e) { downloadVoucherImage(); }
  });
}

function shareVoucherWhatsApp() {
  const v = currentVoucher || {};
  const msg = `*${v.brand_name}*
*${v.badge_label}*

رقم السند: ${v.voucher_no}
التاريخ: ${v.date}
${v.party_title}: ${v.party_name}
المبلغ: ${v.formatted_amount} ${v.currency_label}
التفقيط: ${v.written_amount}
طريقة الدفع: ${v.pay_method}
البيان: ${v.notes}

رمز التحقق: ${v.verify_hash}
رابط الوثيقة:
${window.location.href}`;
  window.open(`https://wa.me/?text=${encodeURIComponent(msg)}`, '_blank');
}
