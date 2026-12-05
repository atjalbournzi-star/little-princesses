import React, { useState } from 'react';
import { closeFiscalYearAPI } from '../../../services/api/fixedAssetsApi.js';

export function YearEndCloseModal({ isOpen, onClose, onClosed, showToast }) {
  const curYear = new Date().getFullYear();
  const [fiscalYear, setFiscalYear] = useState(String(curYear));
  const [closingDate, setClosingDate] = useState(`${curYear}-12-31`);
  const [lockPeriods, setLockPeriods] = useState(true);
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState(false);

  if (!isOpen) return null;

  const handleYearChange = (val) => {
    setFiscalYear(val);
    if (/^\d{4}$/.test(val)) setClosingDate(`${val}-12-31`);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!window.confirm(`هل أنت متأكد من إقفال السنة المالية (${fiscalYear}) وترحيل صافي الأرباح/الخسائر إلى الأرباح المحتجزة؟`)) return;
    setBusy(true);
    try {
      const res = await closeFiscalYearAPI({
        fiscal_year: Number(fiscalYear),
        closing_date: closingDate,
        lock_periods: lockPeriods,
        notes: notes.trim() || undefined,
      });
      showToast && showToast(`تم إقفال السنة المالية (${res.fiscal_year}) بالقيد ${res.closing_entry_no} وقفل ${res.locked_periods_count || 0} فترة`, 'success');
      onClosed && onClosed(res);
      onClose();
    } catch (err) {
      showToast && showToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-3" dir="rtl">
      <div className="w-full max-w-md rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] shadow-xl overflow-hidden animate-fadeIn">
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">إقفال السنة المالية (IFRS Year-End Closing)</h3>
          <button type="button" onClick={onClose} className="w-7 h-7 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 font-bold cursor-pointer"></button>
        </div>
        <form onSubmit={handleSubmit} className="p-5 space-y-3">
          <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 text-xs text-rose-800 dark:text-rose-300">
            عملية سيادية: سيتم تصفير جميع حسابات الإيرادات (4xx) والمصروفات والتكلفة (5xx) وترحيل صافي النتيجة إلى الأرباح المحتجزة (302).
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">السنة المالية *</label>
              <input type="number" min="2020" max="2099" required dir="ltr" value={fiscalYear} onChange={(e) => handleYearChange(e.target.value)} className="w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-mono font-bold text-slate-900 dark:text-white outline-none" />
            </div>
            <div>
              <label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">تاريخ قيد الإقفال *</label>
              <input type="date" required dir="ltr" value={closingDate} onChange={(e) => setClosingDate(e.target.value)} className="w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-mono text-slate-900 dark:text-white outline-none" />
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs font-bold text-slate-700 dark:text-slate-300 cursor-pointer">
            <input type="checkbox" checked={lockPeriods} onChange={(e) => setLockPeriods(e.target.checked)} className="rounded" />
            <span>قفل جميع الفترات المحاسبية الـ 12 لهذه السنة تلقائياً بعد الإقفال</span>
          </label>
          <div>
            <label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">ملاحظات قيد الإقفال</label>
            <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="اختياري..." className="w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs text-slate-900 dark:text-white outline-none" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-600 dark:text-slate-300 cursor-pointer">إلغاء</button>
            <button type="submit" disabled={busy} className="h-9 px-5 rounded-full text-xs font-bold text-white bg-rose-600 hover:bg-rose-700 cursor-pointer disabled:opacity-50">{busy ? 'جاري الإقفال...' : 'تنفيذ الإقفال السنوي'}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
export default YearEndCloseModal;
