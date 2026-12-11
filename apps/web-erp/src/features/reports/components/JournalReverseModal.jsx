import React, { useState, useEffect } from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import { reverseJournalEntryAPI } from '../../../services/api/fixedAssetsApi.js';
import { getLocalTodayIso } from '../../../config/constants.js';

export function JournalReverseModal({ entry, onClose, onReversed, showToast }) {
  const [reason, setReason] = useState('');
  const [revDate, setRevDate] = useState(() => getLocalTodayIso());
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (entry) {
      setReason('');
      setRevDate(getLocalTodayIso());
    }
  }, [entry]);

  if (!entry) return null;

  const handleConfirm = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await reverseJournalEntryAPI({
        id: entry.id,
        entry_no: entry.entry_no,
        reason: reason.trim() || `عكس القيد المحاسبي ${entry.entry_no || entry.id}`,
        reversal_date: revDate,
      });
      showToast && showToast(`تم عكس القيد (${entry.entry_no || entry.id}) بالقيد العكسي ${res.reversal_entry_no || res.entry_no || ''} بنجاح`, 'success');
      onReversed && onReversed(entry, res);
      onClose();
    } catch (err) {
      showToast && showToast(err.message, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppModal isOpen={Boolean(entry)} onClose={onClose} variant="card" size="md" hideHeader backdropClassName="bg-slate-950/60 p-3" panelClassName="rounded-[24px] dark:bg-[#111C38] overflow-hidden animate-fadeIn">
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">عكس قيد يومية مرحّل (IFRS Reversal)</h3>
          <button type="button" onClick={onClose} className="w-7 h-7 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 font-bold cursor-pointer"></button>
        </div>
        <form onSubmit={handleConfirm} className="p-5 space-y-3">
          <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-300">
            سيتم إنشاء قيد عكسي متوازن ومرتبط بالقيد <span className="font-mono font-bold">{entry.entry_no || entry.id}</span> دون حذف القيد الأصلي.
          </div>
          <div>
            <label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">تاريخ القيد العكسي *</label>
            <input type="date" required dir="ltr" value={revDate} onChange={(e) => setRevDate(e.target.value)} className="w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-mono text-slate-900 dark:text-white outline-none" />
          </div>
          <div>
            <label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">سبب العكس *</label>
            <input required value={reason} onChange={(e) => setReason(e.target.value)} placeholder="مثال: تصحيح توجيه حسابي أو إلغاء تسوية..." className="w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs text-slate-900 dark:text-white outline-none" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-600 dark:text-slate-300 cursor-pointer">إلغاء</button>
            <button type="submit" disabled={busy} className="h-9 px-5 rounded-full text-xs font-bold text-white bg-rose-600 hover:bg-rose-700 cursor-pointer disabled:opacity-50">{busy ? 'جاري العكس...' : 'تأكيد عكس القيد'}</button>
          </div>
        </form>
    </AppModal>
  );
}
export default JournalReverseModal;
