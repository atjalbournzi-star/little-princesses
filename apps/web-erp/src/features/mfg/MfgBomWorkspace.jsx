import React, { useCallback, useEffect, useState } from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import KpiCard from '../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../config/rbac.js';
import {
  deleteBomItem, fetchBomItems, formatMfgNum, getActiveStoredUser, saveBomItem,
} from '../../services/api/mfgBomApi.js';

const INP = 'mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';

export function MfgBomWorkspace({ products = [], inventory = [], currentUser, showToast }) {
  const { isAdmin, isAccountant, isWorkshopMgr } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant || isWorkshopMgr;

  const [items, setItems] = useState([]);
  const [filterPid, setFilterPid] = useState('');
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    product_id: '', inventory_id: '', age_size: 'DEFAULT',
    standard_qty: '1.5', allowable_scrap_pct: '5', unit: 'متر', notes: '',
  });

  const loadBom = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const res = await fetchBomItems(filterPid ? { product_id: filterPid } : {});
      setItems(Array.isArray(res) ? res : []);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب معايير BOM', 'error');
    } finally { setBusy(false); }
  }, [authorized, filterPid, showToast]);

  useEffect(() => { loadBom(); }, [loadBom]);

  const handleSave = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await saveBomItem(form);
      if (showToast) showToast('تم حفظ معيار قائمة المواد (BOM) بنجاح');
      setForm((p) => ({ ...p, notes: '' }));
      await loadBom();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر حفظ معيار BOM', 'error');
    } finally { setBusy(false); }
  };

  const handleDelete = async (bomId) => {
    setBusy(true);
    try {
      await deleteBomItem(bomId);
      if (showToast) showToast('تم حذف البند من قائمة المواد المعيارية');
      await loadBom();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر حذف البند', 'error');
    } finally { setBusy(false); }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة ومدير المعمل فقط.</div>;
  }

  const distinctModels = new Set(items.map((x) => x.product_id)).size;
  const avgScrap = items.length ? items.reduce((s, x) => s + Number(x.allowable_scrap_pct || 0), 0) / items.length : 0;

  const cols = [
    { key: 'model_name', header: 'الموديل', render: (r) => r.model_name || r.product_id },
    { key: 'material_name', header: 'الخامة / القماش', render: (r) => r.material_name || r.inventory_id },
    { key: 'age_size', header: 'المقاس', mono: true },
    { key: 'standard_qty', header: 'الكمية المعيارية', numeric: true, render: (r) => `${formatMfgNum(r.standard_qty)} ${r.unit || ''}` },
    { key: 'allowable_scrap_pct', header: 'الهالك المسموح %', numeric: true, render: (r) => `${formatMfgNum(r.allowable_scrap_pct)}%` },
    { key: 'unit_cost', header: 'تكلفة الوحدة', numeric: true, render: (r) => formatMfgNum(r.unit_cost) },
    { key: 'notes', header: 'ملاحظات', render: (r) => r.notes || '' },
    {
      key: 'act', header: 'إجراء',
      render: (r) => (
        <button type="button" disabled={busy} onClick={() => handleDelete(r.id)} className="h-6 px-2.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 cursor-pointer disabled:opacity-50">
          حذف
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-3" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <KpiCard label="بنود BOM المعيارية" value={String(items.length)} ltr />
        <KpiCard label="الموديلات المربوطة بـ BOM" value={String(distinctModels)} tone="sky" ltr />
        <KpiCard label="متوسط الهالك المسموح" value={`${formatMfgNum(avgScrap)}%`} tone="amber" ltr />
      </div>

      <form onSubmit={handleSave} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2">
        <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">إضافة / تحديث معيار خامة في قائمة المواد (Standard BOM)</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2 items-end text-[11px] font-bold">
          <label className="col-span-2">الموديل
            <select value={form.product_id} onChange={(e) => setForm({ ...form, product_id: e.target.value })} className={INP} required>
              <option value="">اختر الموديل...</option>
              {products.slice(0, 150).map((p) => <option key={p.id || p.product_id} value={p.id || p.product_id}>{p.model_name || p.name || p.id}</option>)}
            </select>
          </label>
          <label className="col-span-2">الخامة / القماش
            <select value={form.inventory_id} onChange={(e) => {
              const inv = inventory.find((x) => String(x.id) === e.target.value);
              setForm({ ...form, inventory_id: e.target.value, unit: inv?.unit || form.unit });
            }} className={INP} required>
              <option value="">اختر الخامة...</option>
              {inventory.slice(0, 200).map((i) => <option key={i.id} value={i.id}>{i.name} ({i.unit || 'متر'})</option>)}
            </select>
          </label>
          <label>المقاس<input value={form.age_size} onChange={(e) => setForm({ ...form, age_size: e.target.value })} className={`${INP} font-mono`} required /></label>
          <label>الكمية المعيارية<input type="number" step="0.01" min="0.01" value={form.standard_qty} onChange={(e) => setForm({ ...form, standard_qty: e.target.value })} className={`${INP} font-mono`} required /></label>
          <label>هالك مسموح %<input type="number" step="0.1" min="0" max="100" value={form.allowable_scrap_pct} onChange={(e) => setForm({ ...form, allowable_scrap_pct: e.target.value })} className={`${INP} font-mono`} /></label>
          <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">حفظ المعيار</button>
        </div>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <select value={filterPid} onChange={(e) => setFilterPid(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs">
            <option value="">كل الموديلات</option>
            {products.slice(0, 150).map((p) => <option key={p.id || p.product_id} value={p.id || p.product_id}>{p.model_name || p.name || p.id}</option>)}
          </select>
          <button type="button" disabled={busy} onClick={loadBom} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 cursor-pointer">
            {busy ? 'تحديث...' : 'تحديث'}
          </button>
        </div>
        <div className="overflow-x-auto">
          <DataTable columns={cols} rows={items} rowKey="id" emptyMessage="لا توجد معايير قائمة مواد (BOM) مسجلة بعد" />
        </div>
      </div>
    </div>
  );
}

export default MfgBomWorkspace;
