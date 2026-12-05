import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo } from 'react';
import { SmartSizingMatcher } from '../../factory/utils/smartSizingMatcher.js';
import { TailoringAPI } from '../../../services/api/tailoringApi.js';
import { UnitConversionService } from '../../../services/unitConversionService.js';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';
import { KIDS_MEASUREMENT_FIELDS, ADULT_MEASUREMENT_FIELDS } from '../utils/customerUtils.js';
import { LatinDateInput } from './LatinDateInput.jsx';

// src/features/customers/components/CustomerMeasurementsForm.jsx
// نموذج مدخلات المقاسات الفنية واختيار الموديل والألوان المعتمدة لنمطي الأطفال والكبار

export function CustomerMeasurementsForm({
  portalMeta = {}, currM, activeChildIdx, targetMode, customerName = '', uniqueModels, activeFields,
  inputCls, labelCls, onUpdate, onSelectModel, selectedProduct, fieldErrors = {}, childNameRef, modelSelectRef
}) {
  const mData = currM || {};
  const [sizeMatrices, setSizeMatrices] = useState(() => Array.isArray(portalMeta?.size_matrices) ? portalMeta.size_matrices : []);
  useEffect(() => {
    if (Array.isArray(portalMeta?.size_matrices) && portalMeta.size_matrices.length > 0) { setSizeMatrices(portalMeta.size_matrices); return; }
    let active = true;
    const load = TailoringAPI?.getSizeMatrices ? TailoringAPI.getSizeMatrices('', false) : apiFetch('/api/size-matrices').then(r => r.json());
    Promise.resolve(load).then(res => { if (active) setSizeMatrices(Array.isArray(res?.data) ? res.data : (Array.isArray(res) ? res : [])); }).catch(() => {});
    return () => { active = false; };
  }, [portalMeta?.size_matrices]);
  const segmentOptions = Array.isArray(portalMeta?.segments) ? portalMeta.segments : [];
  const comfortOptions = Array.isArray(portalMeta?.comfort_options) ? portalMeta.comfort_options : [];

  const isSelf = String(mData.wearer_type || (targetMode === 'women_adults' ? 'SELF' : 'DEPENDENT')).toUpperCase() === 'SELF';
  const activeSegment = String(mData.target_segment || (isSelf ? 'WOMEN_APPAREL' : 'GIRLS_DRESS')).toUpperCase();
  const isAdult = targetMode === 'women_adults' || isSelf || activeSegment === 'WOMEN_APPAREL';
  const segMatrices = useMemo(() => (sizeMatrices || []).filter(m => String(m.segment_code || '').toUpperCase() === activeSegment), [sizeMatrices, activeSegment]);
  const fieldsToRender = (Array.isArray(activeFields) && activeFields.length > 0) ? activeFields : (isAdult ? ADULT_MEASUREMENT_FIELDS : KIDS_MEASUREMENT_FIELDS);
  const modelImg = mData.model_image || mData.model_img || selectedProduct?.image_url || selectedProduct?.image || selectedProduct?.image_data;
  const rawColors = selectedProduct?.colors || selectedProduct?.approved_colors || [];
  let approvedColors = [];
  if (Array.isArray(rawColors)) approvedColors = rawColors;
  else if (typeof rawColors === 'string' && rawColors.trim()) {
    try { const p = JSON.parse(rawColors); approvedColors = Array.isArray(p) ? p : [String(p).trim()]; }
    catch (e) { approvedColors = rawColors.split(',').map(s => s.trim()).filter(Boolean); }
  }
  const selectedCol = mData.dress_color || mData.selected_color || '';
  const matchResult = SmartSizingMatcher?.matchClientMeasurementToCategory ? SmartSizingMatcher.matchClientMeasurementToCategory(mData, selectedProduct) : null;
  const varianceAlert = matchResult?.varianceAlert || '';

  const handleSelectStandardSize = (val) => {
    const patch = { manual_tier: val, size_code: val };
    const mat = segMatrices.find(t => String(t.size_label) === String(val));
    if (mat) {
      const isInch = /^(inch|in|إنش|انش)$/i.test(String(mData?.unit || '').trim());
      const conv = (cm) => (cm === null || cm === undefined || cm === '') ? '' : (isInch ? Number((parseFloat(cm) / 2.54).toFixed(1)) : parseFloat(cm));
      if (mat.chest_cm) patch.chest_circ = conv(mat.chest_cm);
      if (mat.waist_cm) patch.waist_circ = conv(mat.waist_cm);
      if (mat.hip_cm) patch.hips_circ = conv(mat.hip_cm);
      if (mat.dress_length_cm) patch.dress_length = conv(mat.dress_length_cm);
      if (mat.shoulder_cm) patch.shoulder_width = conv(mat.shoulder_cm);
      if (mat.sleeve_cm) patch.sleeve_length = conv(mat.sleeve_cm);
    }
    onUpdate(activeChildIdx, patch);
  };

  const fldCls = "w-full h-8 px-2.5 text-xs font-semibold bg-white dark:bg-[#111C38] border border-slate-300 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white placeholder-slate-400 outline-none focus:border-fuchsia-500 transition-all";
  const lblCls = "block text-[10.5px] font-semibold text-slate-700 dark:text-slate-300 mb-1.5 truncate";

  return (
    <div className="space-y-2 select-none" dir="rtl">
      {/* شبكة متوازنة موحّدة لبيانات المستفيدة والموديل والمقاس المعياري والتاريخ */}
      <div className="lp-crm-section-box grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-2 p-2.5 bg-slate-50/80 dark:bg-[#0F172A] rounded-xl border border-slate-200 dark:border-slate-800">
        <div className="lg:col-span-3 min-w-0">
          <label className={lblCls}>نوع المستفيد</label>
          <select value={mData.wearer_type || (isAdult ? 'SELF' : 'DEPENDENT')} onChange={e => {
            const v = e.target.value, isS = v === 'SELF';
            onUpdate(activeChildIdx, { wearer_type: v, target_segment: isS ? 'WOMEN_APPAREL' : 'GIRLS_DRESS', target_mode: isS ? 'women_adults' : 'kids', manual_tier: '', size_code: '', ...(isS && customerName && !mData.child_name ? { child_name: customerName } : {}) });
          }} className={fldCls + " cursor-pointer"}>
            <option value="SELF">العميلة نفسها (مقاس شخصي)</option>
            <option value="DEPENDENT">تابع / ابنة</option>
          </select>
        </div>
        <div className="lg:col-span-3 min-w-0">
          <label className={lblCls}>الفئة القياسية</label>
          <select value={activeSegment} onChange={e => {
            const v = e.target.value;
            onUpdate(activeChildIdx, { target_segment: v, target_mode: v === 'WOMEN_APPAREL' ? 'women_adults' : 'kids', manual_tier: '', size_code: '' });
          }} className={fldCls + " cursor-pointer"}>
            {segmentOptions.map(seg => <option key={seg.code} value={seg.code}>{seg.label}</option>)}
            {activeSegment && !segmentOptions.some(s => s.code === activeSegment) && <option value={activeSegment}>{activeSegment}</option>}
          </select>
        </div>
        <div className="lg:col-span-3 min-w-0">
          <label className={lblCls}>{isSelf ? 'اسم العميلة (شخصي)' : 'اسم المستفيدة / الابنة'} <span className="text-rose-500">*</span></label>
          <input ref={childNameRef} value={mData.child_name || ''} onChange={e => onUpdate(activeChildIdx, 'child_name', e.target.value)} className={fldCls + (fieldErrors.child_name ? ' border-rose-500 ring-2 ring-rose-500/20' : '')} />
          {fieldErrors.child_name && <p className="mt-1 text-[10px] font-bold text-rose-600 dark:text-rose-400">{fieldErrors.child_name}</p>}
        </div>
        <div className="lg:col-span-3 min-w-0">
          <label className={lblCls}>تاريخ المناسبة والتسليم</label>
          <LatinDateInput value={mData.event_date || ''} onChange={v => onUpdate(activeChildIdx, 'event_date', v)} className={fldCls} ariaLabel="تاريخ المناسبة والتسليم" />
        </div>
        <div className="lg:col-span-4 min-w-0">
          <label className={lblCls}>الموديل من الكتالوج <span className="text-rose-500">*</span></label>
          <div className="flex items-center gap-1.5 min-w-0">
            {modelImg && (
              <div className="w-8 h-8 rounded-lg bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 overflow-hidden shrink-0">
                <img src={modelImg} alt="" className="w-full h-full object-cover" />
              </div>
            )}
            <select ref={modelSelectRef} value={mData.selected_model || ''} onChange={e => onSelectModel(e.target.value)} className={fldCls + " min-w-0 flex-1 cursor-pointer" + (fieldErrors.selected_model ? ' border-rose-500 ring-2 ring-rose-500/20' : '')}>
              <option value="">-- اختر الموديل --</option>
              {uniqueModels.map(n => <option key={n} value={n}>{n}</option>)}
            </select>
          </div>
          {fieldErrors.selected_model && <p className="mt-1 text-[10px] font-bold text-rose-600 dark:text-rose-400">{fieldErrors.selected_model}</p>}
        </div>
        <div className="lg:col-span-4 min-w-0">
          <label className={lblCls}>اللون المختار للطلب</label>
          <select value={selectedCol} onChange={e => { const val = e.target.value; onUpdate(activeChildIdx, { dress_color: val, selected_color: val, color: val }); }} className={fldCls + " cursor-pointer"}>
            <option value="">-- اختر اللون المعتمد --</option>
            {approvedColors.map(c => <option key={c} value={c}>{c}</option>)}
            {selectedCol && !approvedColors.includes(selectedCol) && <option value={selectedCol}>{selectedCol}</option>}
          </select>
        </div>
        <div className="lg:col-span-4 min-w-0">
          <div className="flex items-center justify-between mb-1.5">
            <label className="block text-[10.5px] font-semibold text-slate-700 dark:text-slate-300 truncate">المقاس المعياري</label>
            {mData.manual_tier && (
              <button type="button" onClick={() => onUpdate(activeChildIdx, { manual_tier: '', size_code: '' })} className="text-[10px] text-fuchsia-700 dark:text-pink-400 hover:underline cursor-pointer shrink-0">آلي ↺</button>
            )}
          </div>
          <select value={mData.manual_tier || mData.size_code || ''} onChange={e => handleSelectStandardSize(e.target.value)} className={fldCls + " cursor-pointer"}>
            <option value="">-- اختر المقاس المعياري --</option>
            {segMatrices.map(t => <option key={t.id} value={t.size_label}>{t.size_label}</option>)}
          </select>
        </div>
      </div>

      {/* إنذار التباين الفني (Fit Variance Alert) للقصاص */}
      {varianceAlert && (
        <div className="p-1.5 px-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/70 border border-amber-300 dark:border-amber-600/70 text-amber-800 dark:text-amber-200 text-[11px] flex items-center justify-between animate-fadeIn">
          <div className="flex items-center gap-1.5 font-bold">
            <span>{varianceAlert}</span>
          </div>
          <span className="text-[9.5px] px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900/60 text-amber-800 dark:text-amber-300 border border-amber-300 dark:border-amber-700/60 font-sans shrink-0">إنذار فني للورشة</span>
        </div>
      )}

      {/* شريط الألوان المعتمدة للموديل إن وجدت */}
      {approvedColors.length > 0 && (
        <div className="lp-crm-section-box flex items-center gap-1.5 flex-wrap p-1.5 bg-slate-50 dark:bg-[#0B132B] rounded-lg border border-slate-200 dark:border-slate-800 text-[10.5px]">
          <span className="font-bold text-pink-700 dark:text-pink-300 shrink-0">ألوان الموديل المعتمدة:</span>
          {approvedColors.map(col => {
            const isSel = String(selectedCol).trim() === String(col).trim();
            return (
              <button key={col} type="button" onClick={() => onUpdate(activeChildIdx, { dress_color: col, selected_color: col, color: col })}
                className={`h-6 px-2 rounded-md text-[10px] font-bold transition cursor-pointer flex items-center gap-1 ${isSel ? 'lp-brand-active dark:bg-pink-600 text-white shadow-xs font-extrabold' : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white border border-slate-300 dark:border-slate-700'}`}>
                <span>{col}</span>
                {isSel && <span>✓</span>}
              </button>
            );
          })}
        </div>
      )}

      {/* شبكة حقول المقاسات الكاملة */}
      <div className={`grid grid-cols-2 sm:grid-cols-5 ${isAdult ? 'lg:grid-cols-6' : 'lg:grid-cols-5'} gap-2`}>
        {fieldsToRender.map(([f, lbl]) => {
          const val = mData[f], hasVal = val !== undefined && val !== null && val !== '' && !isNaN(parseFloat(val)), num = hasVal ? parseFloat(val) : null;
          const unitLabel = String(mData?.unit || '').trim(), isInch = /^(inch|in|إنش|انش)$/i.test(unitLabel);
          const sub = hasVal ? (isInch ? `≈ ${UnitConversionService ? UnitConversionService.convert(num, 'إنش', 'سم', 1) : (num * 2.54).toFixed(1)} سم` : `≈ ${UnitConversionService ? UnitConversionService.convert(num, 'سم', 'إنش', 1) : (num / 2.54).toFixed(1)}"`) : '';
          return (
            <div key={f} className="p-2 bg-slate-50/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 rounded-xl flex flex-col">
              <div className="flex items-center justify-between text-[10.5px] font-bold text-slate-700 dark:text-slate-300 leading-tight mb-1.5 px-0.5">
                <span className="truncate">{lbl}</span>
                <span className="text-[8.5px] text-slate-500 dark:text-slate-400 font-sans tabular-nums" dir="ltr">{sub}</span>
              </div>
              <div className="relative flex items-center" dir="ltr">
                <input type="text" inputMode="decimal" data-numeric="decimal" lang="en" dir="ltr" placeholder="0.0" style={{ direction: 'ltr', unicodeBidi: 'isolate' }} value={val ?? ''} onChange={e => onUpdate(activeChildIdx, f, InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)}
                  className="h-8 w-full pl-2 pr-9 text-center text-xs font-sans tabular-nums font-bold text-slate-900 dark:text-white bg-white dark:bg-[#111C38] border border-slate-300 dark:border-slate-700 rounded-lg placeholder-slate-400 outline-none focus:ring-2 focus:ring-rose-500/25 focus:border-rose-500 transition-all" />
                {unitLabel && <span className="pointer-events-none absolute right-2 text-[10px] font-semibold text-slate-400 dark:text-slate-400 select-none" dir="rtl">{unitLabel}</span>}
              </div>
            </div>
          );
        })}
      </div>

      {/* تفضيلات الراحة وتعليمات التشغيل والقص */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-2">
        <div className="lp-crm-section-box lg:col-span-7 p-2.5 bg-slate-50/80 dark:bg-[#0F172A] rounded-xl border border-slate-200 dark:border-slate-800">
          <label className="block text-[10.5px] font-bold text-slate-800 dark:text-slate-200 mb-1.5">تفضيلات الراحة والتفصيل:</label>
          <div className="flex flex-wrap gap-1.5">
            {comfortOptions.map(pref => {
              const checked = (mData.comfort_profile || []).includes(pref);
              return (
                <label key={pref} className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[10.5px] font-semibold cursor-pointer transition-all select-none ${checked ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:border-pink-700 dark:text-pink-200 shadow-2xs' : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:border-slate-400 dark:hover:border-slate-600'}`}>
                  <input type="checkbox" checked={checked} onChange={e => {
                    const cur = mData.comfort_profile || [];
                    onUpdate(activeChildIdx, 'comfort_profile', e.target.checked ? [...cur, pref] : cur.filter(p => p !== pref));
                  }} className="sr-only" />
                  <span className={`w-3.5 h-3.5 rounded-full flex items-center justify-center text-[9px] border shrink-0 ${checked ? 'bg-rose-600 text-white border-rose-600 dark:bg-pink-500 dark:border-pink-500' : 'border-slate-300 dark:border-slate-600 bg-slate-50 dark:bg-slate-800'}`}>{checked ? '✓' : ''}</span>
                  <span className="whitespace-nowrap">{pref}</span>
                </label>
              );
            })}
          </div>
        </div>
        <div className="lp-crm-section-box lg:col-span-5 p-2.5 bg-slate-50/80 dark:bg-[#0F172A] rounded-xl border border-slate-200 dark:border-slate-800 flex flex-col">
          <label className="block text-[10.5px] font-bold text-slate-800 dark:text-slate-200 mb-1.5">تعليمات التشغيل والقص للمعمل:</label>
          <textarea rows={2} value={mData.sewing_notes || ''} onChange={e => onUpdate(activeChildIdx, 'sewing_notes', e.target.value)} className="w-full h-[52px] p-1.5 text-xs font-medium bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white placeholder-slate-400 outline-none focus:border-fuchsia-500 resize-none" />
        </div>
      </div>
    </div>
  );
}

export default CustomerMeasurementsForm;
