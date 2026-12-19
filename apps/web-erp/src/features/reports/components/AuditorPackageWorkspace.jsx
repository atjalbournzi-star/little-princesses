import React, { useCallback, useEffect, useState } from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import KpiCard from '../../../components/ui/KpiCard.jsx';
import { getLocalTodayIso } from '../../../config/constants.js';
import { resolveRoleFlags } from '../../../config/rbac.js';
import {
  downloadAuditorPackageZip, fetchAuditorPackageJson, formatFinNum,
  getActiveStoredUser, verifyAuditChainApi,
} from '../../../services/api/fin1Api.js';

export function AuditorPackageWorkspace({ dateRange = {}, currentUser = null, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [startDate, setStartDate] = useState(() => dateRange?.start || `${new Date().getFullYear()}-01-01`);
  const [endDate, setEndDate] = useState(() => dateRange?.end || getLocalTodayIso());
  const [chain, setChain] = useState(null);
  const [manifest, setManifest] = useState(null);
  const [busy, setBusy] = useState(false);

  const handleVerifyChain = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const res = await verifyAuditChainApi();
      setChain(res || null);
      if (showToast) {
        showToast(res?.valid ? 'سلسلة التدقيق التشفيرية سليمة 100% بدون أي تلاعب' : `تحذير: اكتشاف كسر في سلسلة التدقيق (${res?.reason || ''})`, res?.valid ? 'success' : 'error');
      }
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر التحقق من سلسلة التدقيق', 'error');
    } finally { setBusy(false); }
  }, [authorized, showToast]);

  useEffect(() => { handleVerifyChain(); }, [handleVerifyChain]);

  const handlePreviewManifest = async () => {
    setBusy(true);
    try {
      const res = await fetchAuditorPackageJson({ start_date: startDate, end_date: endDate });
      setManifest(res?.manifest || null);
      if (showToast) showToast('تم توليد بيان حزمة المدقق الخارجي وبصمات SHA-256');
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تجهيز حزمة المدقق', 'error');
    } finally { setBusy(false); }
  };

  const handleDownloadZip = async () => {
    setBusy(true);
    try {
      const fname = await downloadAuditorPackageZip({ start_date: startDate, end_date: endDate });
      if (showToast) showToast(`تم تنزيل حزمة المدقق الموقعة (${fname}) بنجاح`);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تنزيل ملف ZIP', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const fileCols = [
    { key: 'filename', header: 'اسم الملف في الحزمة', mono: true },
    { key: 'row_count', header: 'عدد السجلات', numeric: true, render: (r) => formatFinNum(r.row_count) },
    { key: 'size_bytes', header: 'الحجم (بايت)', numeric: true, render: (r) => formatFinNum(r.size_bytes) },
    { key: 'sha256', header: 'بصمة التوقيع SHA-256', mono: true, cellClassName: 'text-[10px] break-all' },
  ];

  return (
    <div className="space-y-3 animate-fadeIn" dir="rtl">
      <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-xs font-bold">
          <span>من:</span>
          <input type="date" dir="ltr" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs" />
          <span>إلى:</span>
          <input type="date" dir="ltr" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs" />
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <button type="button" disabled={busy} onClick={handleVerifyChain} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 cursor-pointer">فحص سلسلة Hash Chain</button>
          <button type="button" disabled={busy} onClick={handlePreviewManifest} className="h-8 px-3 rounded-full text-[11px] font-bold bg-slate-800 dark:bg-slate-700 text-white cursor-pointer">معاينة بيان الحزمة (JSON)</button>
          <button type="button" disabled={busy} onClick={handleDownloadZip} className="h-8 px-3.5 rounded-full text-[11px] font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer">تنزيل حزمة المدقق (ZIP)</button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="سلامة السلسلة التشفيرية" value={chain ? (chain.valid ? 'سليمة 100%' : 'مكسورة / تلاعب') : ''} tone={chain?.valid ? 'emerald' : 'rose'} />
        <KpiCard label="السجلات المفحوصة" value={`${chain?.checked_count ?? 0} / ${chain?.total_count ?? 0}`} tone="sky" ltr />
        <KpiCard label="آخر تسلسل (Head Seq)" value={String(chain?.head_seq ?? chain?.broken_at_seq ?? 0)} ltr />
        <KpiCard label="اتزان ميزان الحزمة" value={manifest ? (manifest.trial_balance_balanced ? 'متزن 100%' : 'غير متزن') : 'اضغط معاينة'} tone={manifest?.trial_balance_balanced ? 'emerald' : 'amber'} />
      </div>

      {chain && (
        <div className={`rounded-2xl border p-3 text-xs space-y-1 ${chain.valid ? 'bg-emerald-50/70 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800' : 'bg-rose-50/70 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800'}`}>
          <div className="font-extrabold">{chain.valid ? 'تأكيد سلامة سجل التدقيق (Immutable SHA-256 Hash Chain)' : `تنبيه أمني: خلل عند السجل ${chain.broken_at_id}  ${chain.reason}`}</div>
          <div dir="ltr" className="font-mono text-[10.5px] break-all text-slate-600 dark:text-slate-300">Head Hash: {chain.head_hash || chain.actual_row_hash || ''}</div>
        </div>
      )}

      {manifest && (
        <div className="bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2.5 overflow-x-auto">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-extrabold">ملفات حزمة المدقق الخارجي ({manifest.schema_version})</div>
            <div dir="ltr" className="font-mono text-[10px] text-slate-500 break-all">Package SHA-256: {manifest.package_sha256}</div>
          </div>
          <DataTable columns={fileCols} rows={manifest.files || []} rowKey="filename" emptyMessage="لا توجد ملفات في الحزمة" />
        </div>
      )}
    </div>
  );
}

export default AuditorPackageWorkspace;
