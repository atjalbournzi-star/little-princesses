import React, { useState, useEffect, useMemo, useRef } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { UnifiedCustomerModalLayout } from './UnifiedCustomerModalLayout.jsx';
import { LatinDateInput } from './LatinDateInput.jsx';
import { validateCustomerStep1, normalizeIsoDate } from '../utils/customerValidation.js';

// src/features/customers/components/CustomerModal.jsx
export function CustomerModal({
  isOpen, onClose, embedded = false, portalMeta = {}, customer, customers = [], onSave, onDeleteCustomer,
  isSaving = false, showToast, currentStep = 1, onSwitchStep
}) {
  const todayStr = normalizeIsoDate(typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10));
  const platformOptions = Array.isArray(portalMeta?.platforms) ? portalMeta.platforms : [];
  const categoryOptions = Array.isArray(portalMeta?.categories) ? portalMeta.categories : [];
  const defaultPlatform = platformOptions[0] || '', defaultCategory = categoryOptions[0] || '';
  const [custId, setCustId] = useState(''), [name, setName] = useState(''), [phone, setPhone] = useState(''), [phoneAlt, setPhoneAlt] = useState('');
  const [platform, setPlatform] = useState(defaultPlatform), [handle, setHandle] = useState(''), [category, setCategory] = useState(defaultCategory);
  const [city, setCity] = useState(''), [street, setStreet] = useState(''), [regDate, setRegDate] = useState(todayStr), [notes, setNotes] = useState('');
  const [importedMeasurements, setImportedMeasurements] = useState([]), [showDropdown, setShowDropdown] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false), [errorBanner, setErrorBanner] = useState(''), [fieldErrors, setFieldErrors] = useState({});
  const dropdownRef = useRef(null), nameInputRef = useRef(null), phoneInputRef = useRef(null);
  useEffect(() => { if (!platform && defaultPlatform) setPlatform(defaultPlatform); if (!category && defaultCategory) setCategory(defaultCategory); }, [defaultPlatform, defaultCategory, platform, category]);
  useEffect(() => {
    setErrorBanner(''); setFieldErrors({});
    const cleanCity = v => (v && String(v).trim().toLowerCase() === 'cloin') ? '' : (v || '');
    if (customer && (customer.id || customer.customer_id || customer.name || customer.phone)) {
      setCustId(customer.customer_id || customer.id || '');
      setName(customer.name || customer.customer_name || ''); setPhone(customer.phone || ''); setPhoneAlt(customer.phone_alt || '');
      setPlatform(customer.platform || defaultPlatform); setHandle(customer.handle || ''); setCategory(customer.category || defaultCategory);
      setCity(cleanCity(customer.city)); setStreet(customer.street || customer.address || ''); setRegDate(normalizeIsoDate(customer.reg_date || customer.created_at || todayStr)); setNotes(customer.notes || '');
      setImportedMeasurements(Array.isArray(customer.measurements) ? customer.measurements : []);
    } else {
      setCustId(''); setName(''); setPhone(''); setPhoneAlt(''); setPlatform(defaultPlatform); setHandle('');
      setCategory(defaultCategory); setCity(''); setStreet(''); setRegDate(todayStr); setNotes(''); setImportedMeasurements([]);
    }
  }, [customer, isOpen, embedded, todayStr]);

  useEffect(() => {
    const handleClickOutside = (e) => { if (dropdownRef.current && !dropdownRef.current.contains(e.target)) setShowDropdown(false); };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const filteredMatches = useMemo(() => {
    if (customer && customer.id) return [];
    const q = (name || '').trim().toLowerCase(), cleanQ = q.replace(/\D/g, '');
    if (!q) return (customers || []).slice(0, 8);
    return (customers || []).filter(c => {
      const cName = String(c.name || c.customer_name || '').toLowerCase(), cPhone = String(c.phone || '').replace(/\D/g, ''), cAlt = String(c.phone_alt || '').replace(/\D/g, ''), cId = String(c.customer_id || c.id || '').toLowerCase();
      return cName.includes(q) || cId.includes(q) || (cleanQ.length > 0 && (cPhone.includes(cleanQ) || cAlt.includes(cleanQ)));
    }).slice(0, 8);
  }, [name, customers, customer]);

  const selectExistingCustomer = (c) => {
    setCustId(c.customer_id || c.id || '');
    setName(c.name || c.customer_name || ''); setPhone(c.phone || ''); setPhoneAlt(c.phone_alt || '');
    setPlatform(c.platform || defaultPlatform); setHandle(c.handle || ''); setCategory(c.category || defaultCategory);
    setCity((c.city && String(c.city).trim().toLowerCase() === 'cloin') ? '' : (c.city || ''));
    setStreet(c.street || c.address || ''); setRegDate(normalizeIsoDate(c.reg_date || c.created_at || todayStr)); setNotes(c.notes || '');
    let prevMeas = Array.isArray(c.measurements) && c.measurements.length > 0 ? c.measurements : [];
    if (!prevMeas.length && Array.isArray(c.children) && c.children.length > 0) {
      prevMeas = c.children.map(ch => ({ child_name: ch.child_name, child_id: ch.id, unit: 'سم' }));
    }
    if (!prevMeas.length) {
      const match = (customers || []).find(x => (x.customer_id === (c.customer_id || c.id) || x.id === (c.customer_id || c.id) || (c.phone && x.phone === c.phone)) && Array.isArray(x.measurements) && x.measurements.length > 0);
      if (match) prevMeas = match.measurements;
    }
    setImportedMeasurements(prevMeas); setShowDropdown(false);
    showToast && showToast(`✅ تم استيراد بيانات (${c.name})${prevMeas.length > 0 ? ` مع ${prevMeas.length} مقاس سابق 📏` : ''}`, 'success');
  };

  const handleSubmit = async (e, proceedToMeasurements = false) => {
    if (e && e.preventDefault) e.preventDefault();
    setErrorBanner(''); setFieldErrors({});
    const v = validateCustomerStep1({ name, phone });
    if (!v.valid) {
      setFieldErrors(v.errors); setErrorBanner(v.message); showToast && showToast(v.message, 'error');
      const targetRef = v.firstField === 'name' ? nameInputRef : phoneInputRef;
      targetRef.current?.focus();
      return;
    }
    setIsSubmitting(true);
    try {
      const finalCustId = isExisting ? (customer.customer_id || customer.id || custId) : '';
      const mList = (importedMeasurements.length > 0 ? importedMeasurements : (customer?.measurements || []));
      const chList = (customer?.children && customer.children.length > 0) ? customer.children : mList.map(m => ({ child_name: m.child_name || '', id: m.child_id || '' }));
      const payload = {
        ...(customer || {}),
        customer_id: finalCustId, name: name.trim(), phone: phone.trim(), phone_alt: phoneAlt.trim(), platform, handle: handle.trim(),
        category, city: city.trim(), street: street.trim(), reg_date: normalizeIsoDate(regDate), notes: notes.trim(),
        measurements: mList, children: chList,
        ledger: customer?.ledger || { total_sales: 0, deposit: 0, total_paid: 0, remaining: 0 }
      };
      if (onSave) {
        const res = await onSave(payload, proceedToMeasurements);
        if (!res) setErrorBanner('تعذر حفظ بيانات العميل، يرجى مراجعة المدخلات ⚠️');
      }
    } catch (err) {
      console.error('Customer save error:', err);
      const msg = err?.message || 'حدث خطأ أثناء حفظ بيانات العميل ⚠️';
      setErrorBanner(msg); showToast && showToast(msg, 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen && !embedded) return null;
  const Layout = UnifiedCustomerModalLayout, busy = isSaving || isSubmitting;
  const inputCls = "w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900/80 text-slate-900 dark:text-white placeholder-slate-400 font-semibold text-xs focus:border-fuchsia-500 outline-none transition-all";
  const labelCls = "block text-[10.5px] font-semibold text-slate-700 dark:text-slate-300 mb-1.5";
  const isExisting = Boolean(customer && (customer.id || customer.customer_id));
  const cNameClean = String(customer?.name || customer?.customer_name || '').trim();
  const modalTitle = (isExisting && cNameClean) ? `بيانات العميل (${cNameClean})` : 'بيانات العميل';

  const footerRightButtons = (
    <div className="flex items-center gap-1.5">
      <button type="button" onClick={onClose} className="lp-crm-btn-secondary h-7 px-3 text-[11px] font-bold text-slate-700 dark:text-slate-300 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-pointer">{embedded ? 'إلغاء / سجل العملاء' : 'إلغاء'}</button>
      {isExisting && onDeleteCustomer && <button type="button" onClick={() => onDeleteCustomer(customer)} className="h-7 px-2.5 text-[11px] font-bold text-red-600 dark:text-red-400 hover:text-white hover:bg-red-600/80 border border-red-300 dark:border-red-500/40 rounded-lg transition-colors flex items-center gap-1 cursor-pointer" title="حذف العميل"><span>حذف العميل</span></button>}
    </div>
  );

  const footerLeftButtons = (
    <div className="flex items-center gap-2">
      <button type="button" onClick={e => handleSubmit(e, false)} disabled={busy} className="h-8 px-3.5 text-xs font-bold rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100 hover:bg-slate-100 dark:hover:bg-slate-700 hover:border-slate-400 shadow-2xs transition flex items-center gap-1 cursor-pointer disabled:opacity-60">{busy ? 'جاري الحفظ...' : 'حفظ كعميل فقط'}</button>
      <button type="button" onClick={e => handleSubmit(e, true)} disabled={busy} className="lp-brand-cta h-8 px-4 dark:bg-purple-700 dark:hover:bg-purple-800 text-white text-xs font-bold rounded-lg transition flex items-center gap-1 cursor-pointer disabled:opacity-60 shadow-xs"><span>{busy ? 'جاري المعالجة...' : 'التالي: المقاسات والتفصيل'}</span><span>←</span></button>
    </div>
  );

  return (
    <Layout
      isOpen={isOpen} embedded={embedded} onClose={onClose} step={1} onSwitchStep={onSwitchStep}
      canJumpForward={isExisting} onBlockedStepClick={(_, msg) => showToast && showToast(msg, 'warning')}
      title={modalTitle} customerCode={isExisting ? custId : ''} footerRight={footerRightButtons} footerLeft={footerLeftButtons}
    >
      <form noValidate onSubmit={e => handleSubmit(e, false)} className="space-y-2">
        {errorBanner && (
          <div className="p-2 rounded-lg bg-rose-50 dark:bg-rose-950/90 border border-rose-300 dark:border-rose-600/80 text-rose-800 dark:text-rose-200 text-xs flex items-center justify-between animate-fadeIn">
            <div className="flex items-center gap-2 font-bold"><span>{errorBanner}</span></div>
            <button type="button" onClick={() => setErrorBanner('')} className="text-rose-600 dark:text-rose-300 hover:text-rose-900 dark:hover:text-white text-xs px-1 cursor-pointer">✕</button>
          </div>
        )}
        {importedMeasurements.length > 0 && (
          <div className="p-2 rounded-lg bg-purple-50 dark:bg-purple-950/40 border border-purple-200 dark:border-purple-800/60 flex items-center justify-between text-xs animate-fadeIn">
            <div className="flex items-center gap-1.5 text-purple-800 dark:text-purple-300 text-[11px] font-medium">
              <span>تم استيراد المقاسات ({importedMeasurements.length} مقاس: {importedMeasurements.map(m => m.child_name || '').filter(Boolean).join('، ')})</span>
            </div>
            <span className="text-[9.5px] font-bold text-purple-700 dark:text-purple-300 bg-white dark:bg-[#0F172A] px-2 py-0.5 rounded border border-purple-200 dark:border-purple-800/40">معتمد للطلب الجديد</span>
          </div>
        )}

        <div className="lp-crm-section-box grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 p-2.5 bg-slate-50/80 dark:bg-[#0F172A] rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="relative" ref={dropdownRef}>
            <div className="flex items-center justify-between mb-1.5">
              <label className="block text-[10.5px] font-semibold text-slate-700 dark:text-slate-300">اسم العميل / المنشأة <span className="text-rose-500">*</span></label>
              {!customer && (
                <button type="button" onClick={() => setShowDropdown(p => !p)} className="text-[9.5px] font-bold text-purple-700 dark:text-purple-300 hover:text-pink-700 dark:hover:text-pink-300 bg-purple-50 dark:bg-purple-950/50 px-1.5 py-0.2 rounded border border-purple-200 dark:border-purple-800/50 transition cursor-pointer" title="استيراد عميل مسجل">🔍 استيراد</button>
              )}
            </div>
            <div className="relative">
              <input ref={nameInputRef} value={name} onChange={e => { setName(e.target.value); if (fieldErrors.name) setFieldErrors(p => ({ ...p, name: '' })); if (!customer) setShowDropdown(true); }} onFocus={() => { if (!customer) setShowDropdown(true); }} className={inputCls + (fieldErrors.name ? ' border-rose-500 ring-2 ring-rose-500/20' : '')} autoComplete="off" />
              {name && !customer && <button type="button" onClick={() => { setName(''); setShowDropdown(true); }} className="absolute left-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-900 dark:hover:text-white text-[10px] cursor-pointer">✕</button>}
            </div>
            {fieldErrors.name && <p className="mt-1 text-[10.5px] font-bold text-rose-600 dark:text-rose-400">{fieldErrors.name}</p>}
            {showDropdown && !customer && (
              <div className="absolute z-50 right-0 left-0 mt-1 bg-white dark:bg-[#0F172A] border border-slate-300 dark:border-slate-700 rounded-xl shadow-2xl max-h-48 overflow-y-auto divide-y divide-slate-200 dark:divide-slate-800 animate-fadeIn">
                <div className="p-1.5 text-[10px] font-bold text-slate-700 dark:text-slate-400 bg-slate-100 dark:bg-slate-900 flex justify-between items-center">
                  <span>{name.trim() ? `نتائج (${name.trim()}):` : 'عملاء سابقون:'}</span>
                  <span className="text-[9.5px] font-mono text-slate-500">{filteredMatches.length}</span>
                </div>
                {filteredMatches.length > 0 ? filteredMatches.map(c => {
                  const mCount = Array.isArray(c.measurements) ? c.measurements.length : 0;
                  return (
                    <div key={c.id || c.customer_id} onClick={() => selectExistingCustomer(c)} className="p-2 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer flex justify-between items-center text-xs transition">
                      <div>
                        <div className="flex items-center gap-1.5"><span className="font-bold text-slate-900 dark:text-white text-[11px]">{c.name || c.customer_name}</span><span className="text-[9px] px-1 rounded bg-purple-100 dark:bg-purple-950 text-purple-700 dark:text-purple-300">{c.category || 'جديد'}</span></div>
                        <div className="flex items-center gap-2 text-[10px] text-slate-500 dark:text-slate-400 font-mono"><span>📞 {c.phone || '—'}</span>{mCount > 0 && <span className="text-purple-700 dark:text-purple-300 font-sans">📏 {mCount}</span>}</div>
                      </div>
                      <span className="text-[9.5px] text-pink-700 dark:text-pink-300 font-bold bg-pink-50 dark:bg-pink-950/60 px-1.5 py-0.5 rounded border border-pink-200 dark:border-pink-800/60">استيراد ↵</span>
                    </div>
                  );
                }) : <div className="p-2.5 text-center text-[10.5px] text-slate-500 dark:text-slate-400">لا يوجد عميل مطابق ⚠️</div>}
              </div>
            )}
          </div>

          <div>
            <div className="flex justify-between items-center mb-1.5">
              <label className="block text-[10.5px] font-semibold text-slate-700 dark:text-slate-300">الهاتف (واتساب) <span className="text-rose-500">*</span></label>
              {phone && <a href={`https://wa.me/${String(phone).replace(/^0+/, '967').replace(/\D/g, '')}`} target="_blank" rel="noopener noreferrer" className="text-[10px] text-cyan-700 dark:text-cyan-400 hover:underline font-bold">💬 واتساب</a>}
            </div>
            <input ref={phoneInputRef} value={phone} onChange={e => { setPhone(e.target.value); if (fieldErrors.phone) setFieldErrors(p => ({ ...p, phone: '' })); }} className={inputCls + " font-sans tabular-nums text-left ltr-num" + (fieldErrors.phone ? ' border-rose-500 ring-2 ring-rose-500/20' : '')} type="tel" lang="en" dir="ltr" style={{ direction: 'ltr', unicodeBidi: 'isolate' }} />
            {fieldErrors.phone && <p className="mt-1 text-[10.5px] font-bold text-rose-600 dark:text-rose-400">{fieldErrors.phone}</p>}
          </div>
          <div><label className={labelCls}>الهاتف الإضافي / البديل</label><input value={phoneAlt} onChange={e => setPhoneAlt(e.target.value)} className={inputCls + " font-sans tabular-nums text-left ltr-num"} type="tel" lang="en" dir="ltr" style={{ direction: 'ltr', unicodeBidi: 'isolate' }} /></div>
          <div><label className={labelCls}>منصة التواصل</label><select value={platform} onChange={e => setPlatform(e.target.value)} className={inputCls + " cursor-pointer"}><option value="">-- اختر --</option>{platformOptions.map(p => <option key={p} value={p}>{p}</option>)}{platform && !platformOptions.includes(platform) && <option value={platform}>{platform}</option>}</select></div>
          <div><label className={labelCls}>اسم الحساب / المعرف</label><input value={handle} onChange={e => setHandle(e.target.value)} className={inputCls} dir="ltr" /></div>
          <div><label className={labelCls}>فئة العميل (CRM Tier)</label><select value={category} onChange={e => setCategory(e.target.value)} className={inputCls + " cursor-pointer"}><option value="">-- اختر --</option>{categoryOptions.map(c => <option key={c} value={c}>{c}</option>)}{category && !categoryOptions.includes(category) && <option value={category}>{category}</option>}</select></div>
          <div><label className={labelCls}>المدينة / المنطقة</label><input value={city} onChange={e => setCity(e.target.value)} className={inputCls} /></div>
          <div><label className={labelCls}>الشارع / العنوان التفصيلي</label><input value={street} onChange={e => setStreet(e.target.value)} className={inputCls} /></div>
          <div><label className={labelCls}>تاريخ التسجيل</label><LatinDateInput value={regDate} onChange={setRegDate} className={inputCls} ariaLabel="تاريخ التسجيل" /></div>
          <div className="sm:col-span-2 lg:col-span-3"><label className={labelCls}>ملاحظات وتفضيلات العميل</label><input value={notes} onChange={e => setNotes(e.target.value)} className={inputCls} /></div>
        </div>
      </form>
    </Layout>
  );
}

export const CustomerBasicInfoModal = CustomerModal;

export default CustomerModal;
