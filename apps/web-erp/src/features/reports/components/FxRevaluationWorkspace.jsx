import React, { useCallback, useEffect, useState } from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import KpiCard from '../../../components/ui/KpiCard.jsx';
import { getLocalTodayIso } from '../../../config/constants.js';
import { resolveRoleFlags } from '../../../config/rbac.js';
import {
  executeFxReval, fetchFxRevalRuns, formatFinNum, getActiveStoredUser, previewFxReval,
} from '../../../services/api/fin1Api.js';

const INP = 'mt-1 w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-mono';

export function FxRevaluationWorkspace({ dateRange = {}, currentUser = null, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [revalDate, setRevalDate] = useState(() => dateRange?.end || getLocalTodayIso());
  const [sarRate, setSarRate] = useState('');
  const [usdRate, setUsdRate] = useState('');
  const [autoReverse, setAutoReverse] = useState(true);
  const [preview, setPreview] = useState(null);
  const [runs, setRuns] = useState([]);
  const [busy, setBusy] = useState(false);

  const loadRuns = useCallback(async () => {
    if (!authorized) return;
    try {
      const list = await fetchFxRevalRuns(30);
      setRuns(Array.isArray(list) ? list : []);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب سجل إعادة التقييم', 'error');
    }
  }, [authorized, showToast]);

  useEffect(() => { loadRuns(); }, [loadRuns]);

  const buildPayload = () => {
    const closing_rates = {};
    if (sarRate && Number(sarRate) > 0) closing_rates.SAR = Number(sarRate);
    if (usdRate && Number(usdRate) > 0) closing_rates.USD = Number(usdRate);
    return {
      revaluation_date: revalDate,
      auto_reverse: autoReverse,
      ...(Object.keys(closing_rates).length > 0 ? { closing_rates } : {}),
    };
  };

  const handlePreview = async (e) => {
    if (e) e.preventDefault();
    setBusy(true);
    try {
      const res = await previewFxReval(buildPayload());
      setPreview(res || null);
      if (showToast) showToast('تم احتساب معاينة إعادة التقييم (IAS 21) بنجاح');
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر احتساب المعاينة', 'error');
    } finally { setBusy(false); }
  };

  const handleExecute = async () => {
    setBusy(true);
    try {
      const res = await executeFxReval(buildPayload());
      if (showToast) showToast(res?.message || `تم ترحيل إعادة التقييم بنجاح (${res?.run_no || res?.status || ''})`);
      setPreview(null);
      await loadRuns();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر ترحيل إعادة التقييم', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const previewItems = Array.isArray(preview?.items) ? preview.items : [];
  const itemCols = [
    { key: 'account_id', header: 'الحساب', mono: true, render: (r) => r.account_code ? `${r.account_code} - ${r.account_name || ''}` : r.account_id },
    { key: 'side', header: 'الطبيعة', mono: true },
    { key: 'currency', header: 'العملة', mono: true },
    { key: 'foreign_balance', header: 'الرصيد الأجنبي', numeric: true, render: (r) => formatFinNum(r.foreign_balance ?? r.net_foreign ?? 0) },
    { key: 'closing_rate', header: 'سعر الإقفال', numeric: true, render: (r) => formatFinNum(r.closing_rate ?? 0) },
    { key: 'diff_base', header: 'فارق التقييم (أساسي)', numeric: true, cellClassName: 'font-extrabold', render: (r) => formatFinNum(r.diff_base ?? 0) },
  ];
  const runCols = [
    { key: 'run_no', header: 'رقم التشغيل', mono: true },
    { key: 'period_key', header: 'الفترة', mono: true },
    { key: 'revaluation_date', header: 'تاريخ التقييم', mono: true },
    { key: 'reversal_date', header: 'تاريخ العكس التلقائي', mono: true, render: (r) => r.reversal_date || '' },
    { key: 'total_gain_base', header: 'أرباح غير محققة', numeric: true, render: (r) => formatFinNum(r.total_gain_base) },
    { key: 'total_loss_base', header: 'خسائر غير محققة', numeric: true, render: (r) => formatFinNum(r.total_loss_base) },
    { key: 'status', header: 'الحالة', align: 'center', mono: true },
  ];

  return (
    <div className="space-y-3 animate-fadeIn" dir="rtl">
      <form onSubmit={handlePreview} className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2.5 text-[11px] font-bold">
        <div className="text-xs font-extrabold text-slate-900 dark:text-white">معاينة وترحيل إعادة تقييم العملات الأجنبية (IAS 21)</div>
        <div className="grid grid-cols-2 sm:grid-cols-6 gap-2 items-end">
          <label>تاريخ التقييم<input type="date" dir="ltr" value={revalDate} onChange={(e) => setRevalDate(e.target.value)} className={INP} required /></label>
          <label>سعر إقفال SAR (اختياري)<input type="number" step="0.0001" dir="ltr" value={sarRate} onChange={(e) => setSarRate(e.target.value)} placeholder="من أسعار الصرف" className={INP} /></label>
          <label>سعر إقفال USD (اختياري)<input type="number" step="0.0001" dir="ltr" value={usdRate} onChange={(e) => setUsdRate(e.target.value)} placeholder="من أسعار الصرف" className={INP} /></label>
          <label className="flex items-center gap-1.5 h-8 cursor-pointer">
            <input type="checkbox" checked={autoReverse} onChange={(e) => setAutoReverse(e.target.checked)} />
            <span>قيد عكسي تلقائي</span>
          </label>
          <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-slate-800 dark:bg-slate-700 text-white cursor-pointer disabled:opacity-50">{busy ? 'جاري الفحص...' : 'معاينة (قراءة فقط)'}</button>
          <button type="button" disabled={busy || !preview || preview.already_posted} onClick={handleExecute} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">ترحيل إعادة التقييم</button>
        </div>
      </form>

      {preview && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
            <KpiCard label="أرباح غير محققة" value={formatFinNum(preview.total_gain_base || 0)} unit={preview.base_currency} tone="emerald" ltr />
            <KpiCard label="خسائر غير محققة" value={formatFinNum(preview.total_loss_base || 0)} unit={preview.base_currency} tone="rose" ltr />
            <KpiCard label="الحسابات النقدية" value={String(previewItems.length)} tone="sky" ltr />
            <KpiCard label={`الفترة (${preview.period_key || ''})`} value={preview.already_posted ? `مرحّل (${preview.existing_run_no})` : 'جاهز للترحيل'} tone={preview.already_posted ? 'amber' : 'emerald'} />
          </div>
          <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 overflow-x-auto">
            <DataTable columns={itemCols} rows={previewItems} rowKey={(r, i) => `${r.account_id}-${r.currency}-${i}`} emptyMessage="لا توجد فروق عملة غير محققة في هذه الفترة" />
          </div>
        </>
      )}

      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2 overflow-x-auto">
        <div className="text-xs font-extrabold text-slate-900 dark:text-white">سجل عمليات إعادة التقييم المرحّلة (FX Revaluation Runs)</div>
        <DataTable columns={runCols} rows={runs} rowKey="id" emptyMessage="لا توجد عمليات إعادة تقييم عملات مرحّلة بعد" />
      </div>
    </div>
  );
}

export default FxRevaluationWorkspace;
