import React, { useCallback, useEffect, useState } from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import KpiCard from '../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../config/rbac.js';
import {
  fetchVarianceReport, formatMfgNum, getActiveStoredUser, postScrapVariance,
} from '../../services/api/mfgBomApi.js';

const INP = 'mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';
const CLOSED_ST = new Set(['delivered', 'completed', 'cancelled', 'canceled', 'مسلم', 'مسلّم', 'ملغي']);

export function MfgVarianceWorkspace({ factory = [], products = [], inventory = [], currentUser, showToast }) {
  const { isAdmin, isAccountant, isWorkshopMgr } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant || isWorkshopMgr;

  const [report, setReport] = useState({ rows: [], count: 0, summary: {} });
  const [filterProd, setFilterProd] = useState('');
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ production_order_id: '', inventory_id: '', scrap_qty: '0.25', notes: '' });

  const openJobs = (factory || []).filter((j) => {
    const st = String(j?.status || '').toLowerCase();
    const src = String(j?.material_source || '').toUpperCase();
    return j?.id && !j.stock_received && !CLOSED_ST.has(st) && src !== 'CUSTOMER_CMT';
  });

  const loadReport = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const res = await fetchVarianceReport(filterProd ? { product_id: filterProd } : {});
      setReport(res && typeof res === 'object' ? res : { rows: [], count: 0, summary: {} });
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب تقرير الهالك والانحراف', 'error');
    } finally { setBusy(false); }
  }, [authorized, filterProd, showToast]);

  useEffect(() => { loadReport(); }, [loadReport]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await postScrapVariance({
        production_order_id: form.production_order_id,
        inventory_id: form.inventory_id,
        scrap_qty: form.scrap_qty,
        notes: form.notes,
      });
      if (showToast) {
        showToast(`تم تسجيل الهالك وترحيل انحراف IAS 2 (مصروف: ${formatMfgNum(res?.total_expensed_variance)})`);
      }
      setForm((p) => ({ ...p, notes: '' }));
      await loadReport();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تسجيل الهالك وترحيل الانحراف', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة ومدير المعمل فقط.</div>;
  }

  const sm = report.summary || {};
  const cols = [
    { key: 'production_order_no', header: 'أمر التشغيل', mono: true },
    { key: 'product_name', header: 'الموديل' },
    { key: 'material_name', header: 'الخامة' },
    { key: 'standard_qty', header: 'المعياري', numeric: true, render: (r) => formatMfgNum(r.standard_qty) },
    { key: 'actual_qty', header: 'الفعلي', numeric: true, render: (r) => formatMfgNum(r.actual_qty) },
    { key: 'scrap_qty', header: 'الهالك', numeric: true, render: (r) => formatMfgNum(r.scrap_qty) },
    { key: 'yield_pct', header: 'العائد %', numeric: true, render: (r) => `${formatMfgNum(r.yield_pct)}%` },
    { key: 'normal_scrap_cost', header: 'هالك طبيعي', numeric: true, render: (r) => formatMfgNum(r.normal_scrap_cost) },
    { key: 'expensed_variance_cost', header: 'انحراف مصروف (IAS 2)', numeric: true, render: (r) => formatMfgNum(r.expensed_variance_cost) },
    { key: 'journal_entry_id', header: 'القيد', mono: true, render: (r) => r.journal_entry_id || '' },
  ];

  return (
    <div className="flex-1 min-h-0 overflow-y-auto custom-scrollbar space-y-3 pb-3" dir="rtl">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="الهالك الطبيعي المرسمل" value={formatMfgNum(sm.total_normal_scrap_capitalized)} ltr />
        <KpiCard label="الهالك غير الطبيعي" value={formatMfgNum(sm.total_abnormal_scrap_cost)} tone="rose" ltr />
        <KpiCard label="انحراف استخدام الخامات" value={formatMfgNum(sm.total_material_usage_variance)} tone="amber" ltr />
        <KpiCard label="إجمالي الانحراف المصروف (IAS 2)" value={formatMfgNum(sm.total_expensed_variance)} tone="sky" ltr />
      </div>

      <form onSubmit={handleSubmit} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2">
        <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">تسجيل هالك خامات وترحيل قيد الانحراف (IAS 2) لأمر تشغيل مفتوح</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 items-end text-[11px] font-bold">
          <label className="col-span-2">أمر التشغيل المفتوح
            <select value={form.production_order_id} onChange={(e) => setForm({ ...form, production_order_id: e.target.value })} className={INP} required>
              <option value="">اختر أمر التشغيل...</option>
              {openJobs.slice(0, 120).map((j) => <option key={j.id} value={j.id}>{j.production_order_no || j.id}  {j.product_name || j.customer_name || ''}</option>)}
            </select>
          </label>
          <label className="col-span-2">الخامة / القماش
            <select value={form.inventory_id} onChange={(e) => setForm({ ...form, inventory_id: e.target.value })} className={INP} required>
              <option value="">اختر الخامة...</option>
              {inventory.slice(0, 200).map((i) => <option key={i.id} value={i.id}>{i.name} ({i.unit || 'متر'})</option>)}
            </select>
          </label>
          <label>كمية الهالك<input type="number" step="0.01" min="0" value={form.scrap_qty} onChange={(e) => setForm({ ...form, scrap_qty: e.target.value })} className={`${INP} font-mono`} required /></label>
          <label>ملاحظة<input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="سبب الهالك" className={INP} /></label>
          <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">ترحيل الانحراف</button>
        </div>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <select value={filterProd} onChange={(e) => setFilterProd(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs">
            <option value="">تصفية بكل الموديلات</option>
            {products.slice(0, 150).map((p) => <option key={p.id || p.product_id} value={p.id || p.product_id}>{p.model_name || p.name || p.id}</option>)}
          </select>
          <button type="button" disabled={busy} onClick={loadReport} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 cursor-pointer">
            {busy ? 'تحديث...' : 'تحديث التقرير'}
          </button>
        </div>
        <div className="overflow-x-auto">
          <DataTable columns={cols} rows={report.rows || []} rowKey="id" emptyMessage="لا توجد سجلات هالك أو انحراف تصنيع مرحّلة بعد" />
        </div>
      </div>
    </div>
  );
}

export default MfgVarianceWorkspace;
