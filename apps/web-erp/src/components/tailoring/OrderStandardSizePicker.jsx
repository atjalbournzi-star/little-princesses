import React, { useState, useEffect, useMemo } from 'react';
import { TailoringAPI } from '../../services/api/tailoringApi.js';

// src/components/tailoring/OrderStandardSizePicker.jsx
// اختيار المقاس القياسي (نساء / بنات / زي مدرسي) مع عرض الأبعاد والتعديلات الموضعية الاختيارية

export function OrderStandardSizePicker({
  sizeMatrixId,
  setSizeMatrixId,
  sizeAdjustments = {},
  setSizeAdjustments,
}) {
const [matrices, setMatrices] = useState([]);
  const [loading, setLoading] = useState(false);
  const [segment, setSegment] = useState('GIRLS_DRESS');
  const [unit, setUnit] = useState('cm');

  useEffect(() => {
    let active = true;
    setLoading(true);
    const load = TailoringAPI?.getSizeMatrices
      ? TailoringAPI.getSizeMatrices('', false)
      : fetch('/api/size-matrices').then(r => r.json());
    Promise.resolve(load)
      .then(res => {
        if (!active) return;
        const rows = Array.isArray(res?.data) ? res.data : (Array.isArray(res) ? res : []);
        setMatrices(rows);
        if (sizeMatrixId) {
          const found = rows.find(m => m.id === sizeMatrixId);
          if (found?.segment_code) setSegment(found.segment_code);
        }
      })
      .catch(() => {})
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const segMatrices = useMemo(
    () => (matrices || []).filter(m => String(m.segment_code || '').toUpperCase() === segment),
    [matrices, segment]
  );

  const selectedMatrix = useMemo(
    () => (matrices || []).find(m => m.id === sizeMatrixId) || null,
    [matrices, sizeMatrixId]
  );

  const dimFields = [
    ['chest_cm', 'الصدر'],
    ['waist_cm', 'الخصر'],
    ['hip_cm', 'الأرداف'],
    ['dress_length_cm', 'الطول'],
    ['shoulder_cm', 'الكتف'],
    ['sleeve_cm', 'الكم'],
  ];

  const toUnit = (cmVal) => {
    if (cmVal === null || cmVal === undefined || cmVal === '') return null;
    const n = Number(cmVal);
    if (isNaN(n)) return null;
    return unit === 'in' ? Math.round((n / 2.54) * 10) / 10 : Math.round(n * 10) / 10;
  };
  const unitLbl = unit === 'in' ? 'إنش' : 'سم';

  const handleAdjChange = (key, val) => {
    const next = { ...(sizeAdjustments || {}) };
    if (val === '' || val === null || val === undefined) delete next[key];
    else {
      const n = parseFloat(val);
      if (!isNaN(n) && n !== 0) next[key] = unit === 'in' ? Math.round(n * 2.54 * 100) / 100 : n;
      else delete next[key];
    }
    setSizeAdjustments && setSizeAdjustments(next);
  };

  return (
    <div className="p-3 rounded-xl border border-indigo-200 dark:border-indigo-800/60 bg-indigo-50/50 dark:bg-indigo-950/20 space-y-2.5 text-xs" dir="rtl">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          {[
            { id: 'WOMEN_APPAREL', label: 'نساء' },
            { id: 'GIRLS_DRESS', label: 'بنات' },
            { id: 'SCHOOL_UNIFORM', label: 'زي مدرسي' },
          ].map(s => (
            <button
              key={s.id}
              type="button"
              onClick={() => { setSegment(s.id); setSizeMatrixId && setSizeMatrixId(''); }}
              className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition cursor-pointer ${
                segment === s.id
                  ? 'bg-indigo-600 text-white shadow-xs'
                  : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700'
              }`}
            >
              {s.label}
            </button>
          ))}
          <div className="flex items-center gap-0.5 bg-white dark:bg-slate-800 p-0.5 rounded-lg border border-slate-200 dark:border-slate-700 mr-1">
            {[['cm', 'سم'], ['in', 'إنش']].map(([u, lbl]) => (
              <button key={u} type="button" onClick={() => setUnit(u)} className={`px-2 py-0.5 rounded text-[10.5px] font-bold cursor-pointer transition ${unit === u ? 'bg-indigo-600 text-white' : 'text-slate-600 dark:text-slate-300'}`}>{lbl}</button>
            ))}
          </div>
        </div>

        <select
          value={sizeMatrixId || ''}
          onChange={e => setSizeMatrixId && setSizeMatrixId(e.target.value)}
          className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 text-xs font-bold min-w-[180px] outline-none focus:border-indigo-500"
          required
        >
          <option value="">{loading ? 'جاري تحميل المقاسات...' : '-- اختر المقاس القياسي --'}</option>
          {segMatrices.map(m => (
            <option key={m.id} value={m.id}>
              {m.size_label} ({m.display_unit || 'cm'})
            </option>
          ))}
        </select>
      </div>

      {selectedMatrix && (
        <div className="grid grid-cols-3 sm:grid-cols-6 gap-1.5">
          {dimFields.map(([key, label]) => {
            const baseVal = selectedMatrix[key];
            const adjCm = sizeAdjustments?.[key];
            const adjDisplay = (adjCm === undefined || adjCm === null || adjCm === '') ? '' : toUnit(adjCm);
            const finalCm = (baseVal !== null && baseVal !== undefined && adjCm !== undefined && adjCm !== '')
              ? (parseFloat(baseVal) + parseFloat(adjCm || 0))
              : baseVal;
            const finalDisplay = toUnit(finalCm);
            return (
              <div key={key} className="p-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-center space-y-1">
                <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400">{label}</div>
                <div className="font-mono text-xs font-black text-slate-900 dark:text-white">
                  {finalDisplay !== null ? `${finalDisplay} ${unitLbl}` : '—'}
                </div>
                <input
                  type="number"
                  step={unit === 'in' ? '0.1' : '0.5'}
                  placeholder="تعديل ±"
                  value={adjDisplay}
                  onChange={e => handleAdjChange(key, e.target.value)}
                  className="w-full h-6 px-1 text-[10px] font-mono text-center rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-800 dark:text-slate-100 outline-none focus:border-indigo-500"
                  title={`تعديل موضعي على ${label} (${unitLbl})`}
                />
              </div>
            );
          })}
        </div>
      )}

      <div className="px-2.5 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 text-amber-800 dark:text-amber-300 text-[10.5px] font-semibold">
        تنبيه: بند المقاس القياسي سيُطبع تلقائياً على فاتورة العميل (اعتماد جدول المقاسات القياسي دون أخذ مقاسات خاصة).
      </div>
    </div>
  );
}

export default OrderStandardSizePicker;
