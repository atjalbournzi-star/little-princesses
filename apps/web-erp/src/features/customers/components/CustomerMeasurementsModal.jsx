import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo, useRef } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { CustomerMeasurementsForm } from './CustomerMeasurementsForm.jsx';
import { UnifiedCustomerModalLayout } from './UnifiedCustomerModalLayout.jsx';
import { BespokeBOMService, useBespokeBOM } from '../hooks/useBespokeBOM.js';
import { ADULT_MEASUREMENT_FIELDS, KIDS_MEASUREMENT_FIELDS, customerUtils } from '../utils/customerUtils.js';
import { validateMeasurementsStep2, getMeasurementRangeViolations, normalizeIsoDate } from '../utils/customerValidation.js';
import { UnitConversionService } from '../../../services/unitConversionService.js';
// src/features/customers/components/CustomerMeasurementsModal.jsx
const MEAS_NUM_KEYS = ['total_height', 'dress_length', 'chest_length', 'skirt_length', 'sleeve_length', 'chest_circ', 'waist_circ', 'shoulder_width', 'armhole_circ', 'neck_circ', 'hips_circ', 'hip_circ', 'arm_circ', 'bust_drop'];
const safeStr = (v, fb = '') => { if (!v) return fb; if (typeof v !== 'object') return String(v); const val = v.ar || v.name || v.model_name || v.label || v.title || v.child_name || v.value; return (val && typeof val !== 'object') ? String(val) : ((val && typeof val === 'object') ? safeStr(val, fb) : fb); };

export function CustomerMeasurementsModal({
  isOpen, onClose, embedded = false, portalMeta = {}, summaryData = null, inventory = [], customer, products = [], currency = {}, onSaveMeasurements, onProceedToFinance, isSaving = false, showToast, getKnownPrincesses, currentStep = 2, onSwitchStep
}) {
  const { calculateAge, emptyMeasurement, KIDS_MEASUREMENT_FIELDS, ADULT_MEASUREMENT_FIELDS } = customerUtils || {};
  const custNameStr = safeStr(customer?.name), derivedChild = (custNameStr ? custNameStr.replace(/^(ام|أم|والدة)\s+/i, '').trim() : '');
  const getEmpty = (mode = 'kids', idx = 0) => (emptyMeasurement ? emptyMeasurement(mode) : { id: Date.now() + idx, child_name: mode === 'women_adults' ? custNameStr : (idx === 0 && derivedChild !== custNameStr ? derivedChild : ''), unit: 'سم', target_mode: mode }), calcAge = calculateAge || (() => '');
  const [measurements, setMeasurements] = useState([]), [activeChildIdx, setActiveChildIdx] = useState(0), [targetMode, setTargetMode] = useState('kids'), [prods, setProds] = useState(products || []), [fieldErrors, setFieldErrors] = useState({});
  const childNameRef = useRef(null), modelSelectRef = useRef(null);
  useEffect(() => { if (products?.length) setProds(products); else apiFetch('/api/products').then(r => r.json()).then(d => { const l = d?.data || d || []; if (l.length) setProds(l); }).catch(() => {}); }, [products]);
  const activeProds = (prods?.length) ? prods : (products || []);
  useEffect(() => {
    if ((!isOpen && !embedded) || !customer) return;
    const cN = v => (v === undefined || v === null || v === '' || parseFloat(v) === 0) ? '' : (parseFloat(v) || v);
    const hydrateList = (raw) => {
      if (!raw || !raw.length) { setMeasurements([getEmpty('kids', 0)]); setActiveChildIdx(0); return; }
      if (raw.some(m => m.target_mode === 'women_adults' || m.hips_circ || m.arm_circ || m.bust_drop)) setTargetMode('women_adults');
      setMeasurements(raw.map((m, i) => {
        const cName = safeStr(m.child_name || m.name || customer?.children?.[i]?.child_name).trim();
        const chName = cName || (m.target_mode === 'women_adults' ? custNameStr : (i === 0 && derivedChild !== custNameStr ? derivedChild : ''));
        const comfort = Array.isArray(m.comfort_profile) ? m.comfort_profile : (typeof m.comfort_profile === 'string' && m.comfort_profile ? m.comfort_profile.replace(/[\[\]']/g, '').split(',').map(s => s.trim()).filter(Boolean) : []);
        const rawU = String(m.unit || '').trim(), u = /^(inch|in|إنش|انش)$/i.test(rawU) ? 'إنش' : 'سم', dL = cN(m.dress_length ?? m.dress_len), tH = cN(m.total_height ?? m.total_len), mod = m.selected_model || m.model_name || '';
        const o = { id: m.id || (Date.now() + i), child_id: m.child_id || customer?.children?.[i]?.id || '', child_name: chName, wearer_type: m.wearer_type || (m.target_mode === 'women_adults' ? 'SELF' : 'DEPENDENT'), target_segment: m.target_segment || (m.target_mode === 'women_adults' ? 'WOMEN_APPAREL' : 'GIRLS_DRESS'), target_mode: m.target_mode || (raw.some(x => x.target_mode === 'women_adults') ? 'women_adults' : 'kids'), unit: u, selected_model: mod, dress_color: m.dress_color || '', meas_date: normalizeIsoDate(m.meas_date || m.measurement_date || (typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : '')), event_date: normalizeIsoDate(m.event_date || m.date || ''), model_image: m.model_image || m.model_img || '', total_height: tH, dress_length: dL, fabric_type: m.fabric_type || '', fabric_meters: cN(m.fabric_meters), adjusted_price: cN(m.adjusted_price), comfort_profile: comfort, sewing_notes: m.sewing_notes || m.notes || '', estimated_age: m.estimated_age || calcAge(dL || tH, mod, u, activeProds), fabrics_breakdown: m.fabrics_breakdown || [] };
        MEAS_NUM_KEYS.forEach(f => { o[f] = cN(m[f]); });
        if (!o.hips_circ && o.hip_circ) o.hips_circ = o.hip_circ;
        return o;
      }));
      setActiveChildIdx(0);
    };
    if (customer.measurements?.length) hydrateList(customer.measurements);
    else if (customer.children?.length) hydrateList(customer.children);
    else {
      const cid = customer.customer_id || customer.id;
      if (!cid || cid.startsWith('CUST-NEW')) return setMeasurements([getEmpty('kids', 0)]);
      apiFetch('/api/crm/customers').then(r => r.json()).then(d => { const l = d?.data || d || [], m = l.find(c => (c.customer_id || c.id) === cid || (customer.phone && c.phone === customer.phone)); hydrateList(m?.measurements?.length ? m.measurements : m?.children); }).catch(() => setMeasurements([getEmpty('kids', 0)]));
    }
  }, [customer, isOpen, embedded]);
  const currM = measurements[activeChildIdx] || measurements[0] || getEmpty(targetMode, 0);
  const effectiveIsAdult = String(currM?.wearer_type || '').toUpperCase() === 'SELF' || String(currM?.target_segment || '').toUpperCase() === 'WOMEN_APPAREL' || currM?.target_mode === 'women_adults' || targetMode === 'women_adults';
  const effectiveMode = effectiveIsAdult ? 'women_adults' : 'kids', activeFields = (effectiveIsAdult ? ADULT_MEASUREMENT_FIELDS : KIDS_MEASUREMENT_FIELDS) || [];
  const knownPrincesses = useMemo(() => typeof getKnownPrincesses === 'function' ? getKnownPrincesses(customer) : [], [customer, getKnownPrincesses]);
  const dLen = parseFloat(currM?.dress_length || currM?.dress_len), cCirc = parseFloat(currM?.chest_circ || currM?.chest_circumference), hasBasicMeasurements = !isNaN(dLen) && dLen > 0 && !isNaN(cCirc) && cCirc > 0;
  const selectedProduct = useMemo(() => activeProds.find(x => safeStr(x.name || x.model_name).trim() === safeStr(currM?.selected_model).trim()) || null, [activeProds, currM?.selected_model]);
  const bespokeBOM = useMemo(() => {
    if (!hasBasicMeasurements) return { ageTier: '6-9Y', calculatedBomItems: [], calculatedPrice: 0, bomSummary: '' };
    return (BespokeBOMService?.deriveBespokeBOM ? BespokeBOMService.deriveBespokeBOM(selectedProduct, currM, targetMode) : null) || { ageTier: '6-9Y', calculatedBomItems: [], calculatedPrice: 0, bomSummary: '' };
  }, [selectedProduct, currM, targetMode, hasBasicMeasurements]);
  const { ageTier: calculatedAgeTier, calculatedBomItems, calculatedPrice } = bespokeBOM;
  const isCurrInch = /^(inch|in|إنش|انش)$/i.test(String(currM?.unit || '').trim());
  const outOfRangeViolations = useMemo(() => getMeasurementRangeViolations(currM, isCurrInch, targetMode, UnitConversionService?.convert), [currM, isCurrInch, targetMode]);
  const uniqueModels = useMemo(() => {
    const s = new Set();
    activeProds.forEach(p => { const n = safeStr(p.name || p.model_name).trim(); if (n) s.add(n); });
    measurements.forEach(m => { const n = safeStr(m.selected_model || m.model_name).trim(); if (n) s.add(n); });
    if (safeStr(currM?.selected_model).trim()) s.add(safeStr(currM?.selected_model).trim());
    return Array.from(s).filter(Boolean);
  }, [activeProds, measurements, currM?.selected_model]);
  const updateMeasurement = (idx, field, value) => {
    if (field === 'child_name' || (field && typeof field === 'object' && field.child_name !== undefined)) setFieldErrors(p => (p.child_name ? { ...p, child_name: '' } : p));
    setMeasurements(prev => prev.map((m, i) => {
      if (i !== idx) return m;
      const next = (field && typeof field === 'object') ? { ...m, ...field } : { ...m, [field]: value };
      if (next.target_mode && next.target_mode !== targetMode) setTargetMode(next.target_mode);
      if ((field && typeof field === 'object') || ['dress_length', 'total_height', 'selected_model', 'unit'].includes(field)) next.estimated_age = calcAge(next.dress_length || next.total_height, next.selected_model, next.unit, activeProds);
      return next;
    }));
  };
  const handleSelectModel = (modelName) => {
    if (modelName) setFieldErrors(p => (p.selected_model ? { ...p, selected_model: '' } : p));
    const p = activeProds.find(x => safeStr(x.name || x.model_name).trim() === safeStr(modelName).trim()), img = p?.image_url || p?.image || p?.image_data || '', pId = p?.id || p?.product_id || '';
    let rawCols = p?.colors || p?.approved_colors || [];
    if (typeof rawCols === 'string') { try { rawCols = JSON.parse(rawCols); } catch (e) { rawCols = rawCols.split(',').map(s => s.trim()).filter(Boolean); } }
    const cols = Array.isArray(rawCols) ? rawCols : [], matchedCol = cols.includes(currM?.dress_color) ? currM.dress_color : (cols[0] || '');
    setMeasurements(prev => prev.map((m, i) => i === activeChildIdx ? { ...m, selected_model: modelName, model_id: pId, product_id: pId, model_image: img, model_img: img, dress_color: matchedCol, selected_color: matchedCol, color: matchedCol } : m));
  };
  const formatSavedLength = (p) => {
    if (!p) return '';
    const rawLen = parseFloat(p.dress_length || p.dress_len);
    if (isNaN(rawLen) || rawLen <= 0) return '';
    const pMeas = (customer?.measurements || []).find(m => String(m.child_name || m.name || '').trim() === String(p.child_name || '').trim());
    const rawU = String(p.unit || pMeas?.unit || '').trim(), isPInch = /^(inch|in|إنش|انش)$/i.test(rawU) || (!rawU && rawLen <= 45);
    const val = isCurrInch ? (isPInch ? rawLen : (rawLen / 2.54)) : (isPInch ? (rawLen * 2.54) : rawLen);
    return `${Number(val.toFixed(1))} ${isCurrInch ? 'إنش' : 'سم'}`;
  };
  const toggleUnit = (idx) => {
    const m = measurements?.[idx] || currM || measurements?.[0];
    if (!m) return;
    const isInch = /^(inch|in|إنش|انش)$/i.test(String(m?.unit || '').trim()), fromU = isInch ? 'إنش' : 'سم', toU = isInch ? 'سم' : 'إنش';
    const conv = (v) => (v === undefined || v === null || v === '' || isNaN(parseFloat(v))) ? v : (UnitConversionService?.convert ? UnitConversionService.convert(parseFloat(v), fromU, toU, 1) : parseFloat((isInch ? (parseFloat(v) * 2.54) : (parseFloat(v) / 2.54)).toFixed(1)));
    const upd = { ...m, unit: toU };
    ['total_height','dress_length','chest_length','skirt_length','sleeve_length','chest_circ','waist_circ','shoulder_width','armhole_circ','neck_circ','hips_circ','arm_circ','bust_drop'].forEach(f => { if (m[f] !== undefined && m[f] !== null && m[f] !== '' && !isNaN(parseFloat(m[f]))) upd[f] = conv(m[f]); });
    upd.estimated_age = calcAge(upd.dress_length || upd.total_height, upd.selected_model, upd.unit, activeProds);
    setMeasurements(prev => (prev && prev.length) ? prev.map((item, i) => i === idx ? upd : item) : [upd]);
  };
  const handleSelectKnownPrincess = (p) => {
    const cN = v => (v === undefined || v === null || v === '' || parseFloat(v) === 0) ? '' : (parseFloat(v) || v), pMeas = (customer?.measurements || []).find(m => String(m.child_name || m.name || '').trim() === String(p.child_name || '').trim()) || p;
    const rawU = String(p.unit || pMeas?.unit || '').trim(), rawL = parseFloat(p.dress_length || pMeas.dress_length), isPInch = /^(inch|in|إنش|انش)$/i.test(rawU) || (!rawU && rawL <= 45), factor = (isPInch !== isCurrInch) ? (isCurrInch ? (1 / 2.54) : 2.54) : 1;
    setMeasurements(prev => prev.map((m, i) => {
      if (i !== activeChildIdx) return m;
      const upd = { ...m, child_name: p.child_name || m.child_name, selected_model: p.selected_model || p.model_name || m.selected_model, unit: isCurrInch ? 'إنش' : 'سم' };
      ['total_height','dress_length','chest_length','skirt_length','sleeve_length','chest_circ','waist_circ','shoulder_width','armhole_circ','neck_circ'].forEach(f => { const val = cN(pMeas[f] !== undefined ? pMeas[f] : p[f]); if (val !== '') { const n = parseFloat(val); upd[f] = isNaN(n) ? val : (factor === 1 ? n : parseFloat((n * factor).toFixed(1))); } });
      upd.estimated_age = calcAge(upd.dress_length || upd.total_height, upd.selected_model, upd.unit, activeProds);
      return upd;
    }));
    showToast && showToast(`✨ تم ربط مقاسات (${safeStr(p.child_name)}) بنجاح`);
  };
  const buildEnriched = () => {
    const v = validateMeasurementsStep2(measurements);
    if (!v.valid) {
      setActiveChildIdx(v.index); setFieldErrors(v.errors); showToast && showToast(v.message, 'error');
      setTimeout(() => (v.firstField === 'child_name' ? childNameRef : modelSelectRef).current?.focus(), 0);
      return null;
    }
    setFieldErrors({});
    return measurements.map((m, idx) => {
      const isAd = targetMode === 'women_adults', p = activeProds.find(x => safeStr(x.name || x.model_name).trim() === safeStr(m.selected_model).trim());
      const bData = BespokeBOMService?.deriveBespokeBOM ? BespokeBOMService.deriveBespokeBOM(p, m, targetMode) : null;
      const mImg = m.model_image || m.model_img || p?.image_url || p?.image || '', mId = m.model_id || m.product_id || p?.id || '', col = m.selected_color || m.dress_color || m.color || '';
      const fbList = bData?.calculatedBomItems || m.fabrics_breakdown || m.bom_items || [];
      const vAlert = bData?.varianceAlert || '', oNotes = m.sewing_notes || m.notes || '', fNotes = vAlert && !oNotes.includes('تنبيه فني') ? (oNotes ? `${oNotes} | ${vAlert}` : vAlert) : oNotes;
      const wType = String(m.wearer_type || (isAd ? 'SELF' : 'DEPENDENT')).toUpperCase();
      const tSeg = String(m.target_segment || (wType === 'SELF' ? 'WOMEN_APPAREL' : 'GIRLS_DRESS')).toUpperCase();
      const chNameVal = safeStr(m.child_name).trim() || (wType === 'SELF' || isAd ? (custNameStr || 'العميلة نفسها') : '');
      return {
        ...m, id: m.id || m.measurement_id || (Date.now() + idx), measurement_id: m.id || m.measurement_id || (Date.now() + idx),
        child_id: wType === 'SELF' ? '' : (m.child_id || customer?.children?.[idx]?.id || ''), wearer_type: wType, target_segment: tSeg,
        hip_circ: m.hips_circ || m.hip_circ || '', arm_circ: m.arm_circ || '', armpit_circ: m.armhole_circ || m.armpit_circ || '',
        target_mode: targetMode, child_name: chNameVal,
        model_id: mId, product_id: mId, model_image: mImg, model_img: mImg, image_url: mImg, dress_color: col, color: col, selected_color: col,
        age_tier: bData?.ageTier || (isAd ? 'M' : '6-9Y'), size_code: bData?.ageTier || (isAd ? 'M' : '6-9Y'), estimated_age: isAd ? 'مقاس كبار / نسائي' : (m.estimated_age || bData?.ageTier || '6-9Y'),
        adjusted_price: bData?.calculatedPrice || parseFloat(m.adjusted_price || 0), price: bData?.calculatedPrice || parseFloat(m.adjusted_price || 0), total_amount: bData?.calculatedPrice || parseFloat(m.adjusted_price || 0), bom_items: fbList, fabrics_data: fbList, fabrics_breakdown: fbList, fabric_summary: bData?.bomSummary || '', sewing_notes: fNotes, notes: fNotes
      };
    });
  };
  const handleSave = async (andProceed = false) => {
    const enriched = buildEnriched();
    if (!enriched) return;
    if (andProceed && (!customer?.id || customer?.isDraftOrder || customer?.isNew)) {
      if (onProceedToFinance) onProceedToFinance(enriched, { ...customer, measurements: enriched });
      return;
    }
    if (!onSaveMeasurements) return andProceed && onProceedToFinance ? onProceedToFinance(enriched) : (onClose && onClose());
    try {
      const saved = await onSaveMeasurements(customer, enriched);
      if (saved) { if (saved.measurements?.length) setMeasurements(saved.measurements); if (andProceed && onProceedToFinance) onProceedToFinance(saved.measurements || enriched, saved); else onClose && onClose(); }
    } catch (err) { showToast && showToast(err?.message || 'فشل حفظ المقاسات بالسيرفر ⚠️', 'error'); }
  };
  if ((!isOpen && !embedded) || !customer) return null;
  const Layout = UnifiedCustomerModalLayout, isAdult = effectiveIsAdult, Form = CustomerMeasurementsForm;
  const custTitleName = safeStr(customer?.name).trim();
  const modalTitle = custTitleName ? `المقاسات والتفصيل (${custTitleName})` : 'المقاسات والتفصيل';
  const stockPool = (Array.isArray(portalMeta?.inventory_summary) && portalMeta.inventory_summary.length) ? portalMeta.inventory_summary : (Array.isArray(inventory) ? inventory : []);
  const getStockMatch = (it) => stockPool.find(s => (it?.inventory_id && String(s.id) === String(it.inventory_id)) || (it?.name && String(s.name || '').trim() === String(it.name).trim()));
  const handleBackToStep1 = () => { const enriched = (measurements.some(m => safeStr(m.child_name).trim()) ? buildEnriched() : null) || measurements; if (onProceedToFinance) onProceedToFinance(enriched, { ...customer, measurements: enriched }); if (onSwitchStep) onSwitchStep(1); };
  const baseCurrObj = (portalMeta?.currencies || []).find(c => c.is_base) || (portalMeta?.currencies || [])[0] || {};
  const activeCurrMeta = (portalMeta?.currencies || []).find(c => String(c.code || '').toUpperCase() === String(currency?.code || '').toUpperCase()) || baseCurrObj;
  const currLabel = safeStr(activeCurrMeta?.symbol || activeCurrMeta?.code || currency?.symbol || currency?.code || '');
  const isExistingCust = Boolean(customer && !customer.isNew && (customer.id || customer.customer_id));
  const netLive = hasBasicMeasurements ? (Number(calculatedPrice) || Number(summaryData?.netAmount || 0)) : Number(summaryData?.netAmount || 0);
  const paidLive = Number(summaryData?.paidAmount || 0);
  const liveSummary = {
    ...(summaryData || {}),
    customerName: custTitleName || summaryData?.customerName || '—',
    wearerName: safeStr(currM?.child_name) || summaryData?.wearerName || '—',
    modelName: safeStr(selectedProduct?.name || selectedProduct?.model_name || currM?.selected_model) || summaryData?.modelName || '—',
    netAmount: netLive, paidAmount: paidLive, remainingAmount: Math.max(0, netLive - paidLive), currencySymbol: currLabel || summaryData?.currencySymbol || '',
  };
  return (
    <Layout isOpen={isOpen} embedded={embedded} onClose={onClose} step={2} onSwitchStep={onSwitchStep} canJumpForward={isExistingCust} onBlockedStepClick={(_, msg) => showToast && showToast(msg, 'warning')} summaryData={liveSummary} title={modalTitle} customerCode={isExistingCust ? (customer?.customer_id || customer?.id) : ''}
      footerRight={<div className="flex items-center gap-1.5"><button type="button" onClick={onClose} className="lp-crm-btn-secondary h-7 px-3 text-[11px] font-bold text-slate-700 dark:text-slate-300 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-pointer">{embedded ? 'إلغاء / سجل العملاء' : 'إلغاء'}</button>{onSwitchStep && <button type="button" onClick={handleBackToStep1} className="lp-crm-btn-secondary h-7 px-3 text-[11px] font-bold text-slate-700 dark:text-slate-300 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors cursor-pointer flex items-center gap-1"><span>→</span><span>السابق: بيانات العميل</span></button>}</div>}
      footerLeft={<div className="flex items-center gap-1.5"><button type="button" onClick={() => handleSave(false)} disabled={isSaving} className="lp-crm-btn-secondary h-7 px-3 border border-slate-300 dark:border-pink-700/60 bg-white dark:bg-transparent text-slate-700 dark:text-pink-300 hover:bg-slate-50 dark:hover:bg-pink-950/40 text-[11px] font-bold rounded-lg transition cursor-pointer disabled:opacity-60">{isSaving ? 'جاري الحفظ...' : 'حفظ المقاسات فقط'}</button><button type="button" onClick={() => handleSave(true)} disabled={isSaving} className="lp-brand-cta h-7 px-3.5 text-[11px] font-bold dark:bg-pink-600 dark:hover:bg-pink-700 text-white rounded-lg shadow-xs transition flex items-center gap-1 cursor-pointer disabled:opacity-60"><span>التالي: الحساب المالي</span><span>←</span></button></div>}>
      <div className="space-y-2">
        <div className="flex items-center justify-between flex-wrap gap-1.5 pb-1 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-1 overflow-x-auto no-scrollbar">
            {measurements.map((m, idx) => { const isSelfTab = String(m.wearer_type || '').toUpperCase() === 'SELF'; return <button key={m.id || idx} type="button" onClick={() => setActiveChildIdx(idx)} className={`px-2.5 py-0.5 rounded-md text-[10.5px] font-bold border cursor-pointer transition ${activeChildIdx === idx ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70' : 'bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-300 dark:border-slate-700 hover:border-slate-400 dark:hover:border-slate-600'}`}>{safeStr(m.child_name, isSelfTab ? `العميلة (${idx + 1})` : `مستفيد (${idx + 1})`)}</button>; })}
            <button type="button" onClick={() => { setMeasurements(p => [...p, getEmpty(effectiveMode)]); setActiveChildIdx(measurements.length); }} className="lp-crm-kpi-chip px-2 py-0.5 rounded-md text-[10.5px] font-bold bg-pink-50 dark:bg-pink-950/40 text-pink-700 dark:text-pink-300 border border-pink-300 dark:border-pink-800/60 cursor-pointer">+ مستفيد آخر</button>
          </div>
          <div className="flex items-center gap-1.5">
            <div className="inline-flex items-center rounded-lg bg-slate-100 dark:bg-slate-800 p-0.5 border border-slate-200 dark:border-slate-700" role="group" aria-label="وحدة القياس">
              <button type="button" onClick={() => { if (isCurrInch) toggleUnit(activeChildIdx); }} className={`px-2.5 py-0.5 rounded-md text-[10.5px] font-bold transition cursor-pointer border ${!isCurrInch ? 'bg-white dark:bg-slate-900 text-rose-800 dark:text-pink-300 border-rose-200 dark:border-pink-800/60 shadow-2xs' : 'border-transparent text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}`}>سم</button>
              <button type="button" onClick={() => { if (!isCurrInch) toggleUnit(activeChildIdx); }} className={`px-2.5 py-0.5 rounded-md text-[10.5px] font-bold transition cursor-pointer border ${isCurrInch ? 'bg-white dark:bg-slate-900 text-rose-800 dark:text-pink-300 border-rose-200 dark:border-pink-800/60 shadow-2xs' : 'border-transparent text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}`}>إنش</button>
            </div>
            {measurements.length > 1 && <button type="button" onClick={() => { setMeasurements(p => p.filter((_, i) => i !== activeChildIdx)); setActiveChildIdx(0); }} className="px-1.5 py-0.5 text-[10px] font-bold text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded cursor-pointer">حذف</button>}
          </div>
        </div>
        {!isAdult && knownPrincesses.length > 0 && <div className="lp-crm-section-box flex items-center gap-1.5 flex-wrap p-1.5 bg-slate-50 dark:bg-slate-950 rounded-lg border border-slate-200 dark:border-slate-800"><span className="text-[10px] font-bold text-slate-700 dark:text-slate-400">مقاسات محفوظة:</span>{knownPrincesses.map((p, idx) => <button key={idx} type="button" onClick={() => handleSelectKnownPrincess(p)} className="lp-crm-kpi-chip px-2 py-0.5 rounded text-[10px] font-bold bg-purple-50 dark:bg-purple-950/50 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800/50 transition cursor-pointer">{safeStr(p.child_name)}{formatSavedLength(p) ? ` (${formatSavedLength(p)})` : ''}</button>)}</div>}
        {Form && <Form portalMeta={portalMeta} currM={currM} activeChildIdx={activeChildIdx} targetMode={effectiveMode} customerName={custNameStr} uniqueModels={uniqueModels} activeFields={activeFields} onUpdate={updateMeasurement} onSelectModel={handleSelectModel} selectedProduct={selectedProduct} fieldErrors={fieldErrors} childNameRef={childNameRef} modelSelectRef={modelSelectRef} />}
        {outOfRangeViolations.length > 0 && <div className="p-1.5 px-2.5 rounded-md bg-amber-50 dark:bg-amber-950/60 border border-amber-300 dark:border-amber-700/60 text-amber-800 dark:text-amber-300 text-[10.5px] font-bold">تنبيه: قيمة ({outOfRangeViolations.join('، ')}) خارج النطاق المعتاد، يرجى التحقق من الرقم المدخل.</div>}
        {hasBasicMeasurements ? (
          <div data-testid="bom-consumption-panel" className="lp-crm-section-box flex flex-wrap items-center justify-between gap-2 py-1.5 px-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[10.5px] font-bold">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-fuchsia-800 dark:text-cyan-400">الموديل: {safeStr(selectedProduct?.name || selectedProduct?.model_name || currM.selected_model, '—')}</span>
              <span className={`px-1.5 py-0.5 rounded border text-[10px] font-sans tabular-nums ${bespokeBOM?.isExceeded ? 'bg-amber-50 dark:bg-amber-950/80 text-amber-800 dark:text-amber-300 border-amber-300 dark:border-amber-600/80' : 'lp-crm-kpi-chip bg-pink-50 dark:bg-pink-950/60 text-pink-700 dark:text-pink-300 border-pink-200 dark:border-pink-700/60'}`}>الفئة: {calculatedAgeTier}</span>
              {calculatedBomItems?.map((item, idx) => { const st = getStockMatch(item); const avail = st ? Number(st.quantity || 0) : null; const low = avail !== null && avail < Number(item?.qty || 0); return (<span key={idx} className={`px-1.5 py-0.5 rounded border text-[10px] tabular-nums ${low ? 'bg-amber-50 dark:bg-amber-950/50 text-amber-800 dark:text-amber-300 border-amber-300 dark:border-amber-700' : 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white border-slate-200 dark:border-slate-700'}`}>{safeStr(item?.name || item, 'خامة')}: {Number(item?.qty || 0).toFixed(2)} {safeStr(item?.unit, 'متر')}{avail !== null ? ` (المتوفر: ${avail})` : ''}</span>); })}
            </div>
            <div className="text-slate-900 dark:text-emerald-400 font-black whitespace-nowrap text-xs font-sans tabular-nums" dir="ltr">الإجمالي: {Number(calculatedPrice || 0).toLocaleString('en-US')} {currLabel}</div>
          </div>
        ) : (
          <div data-testid="bom-consumption-panel" className="lp-crm-section-box flex items-center justify-center py-1.5 px-2.5 rounded-lg bg-slate-50 dark:bg-slate-950/80 border border-dashed border-slate-300 dark:border-slate-700 text-slate-500 dark:text-slate-400 text-[10.5px] font-semibold text-center">أدخل المقاسات لحساب استهلاك الأقمشة والتكلفة وتوافر المخزون تلقائياً</div>
        )}
      </div>
    </Layout>
  );
}
export const BespokeMeasurementsModal = CustomerMeasurementsModal;
export default CustomerMeasurementsModal;
