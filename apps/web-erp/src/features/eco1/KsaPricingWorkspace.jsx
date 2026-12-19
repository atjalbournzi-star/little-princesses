import React, { useCallback, useEffect, useState } from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import KpiCard from '../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../config/rbac.js';
import {
  fetchKsaCatalog, fetchPriceLists, formatEcoNum, getActiveStoredUser, savePriceList, savePriceListItem,
} from '../../services/api/eco1Api.js';

const REGIME_LABELS = { SA_LOCAL_15: 'السعودية 15% VAT', EXPORT_0: 'تصدير صفري 0%', YE_EXEMPT_0: 'اليمن معفى 0%' };

export function KsaPricingWorkspace({ products = [], currentUser, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [lists, setLists] = useState([]);
  const [selectedCode, setSelectedCode] = useState('');
  const [catalog, setCatalog] = useState(null);
  const [busy, setBusy] = useState(false);

  const [plForm, setPlForm] = useState({
    code: 'ksa-retail-sar', name_ar: 'قائمة أسعار السعودية (SAR)', market_code: 'SA',
    currency: 'SAR', tax_regime: 'SA_LOCAL_15', fx_rate_from_base: '1', default_shipping_fee: '35', default_customs_pct: '0.05',
  });
  const [itemForm, setItemForm] = useState({
    sku: '', product_name_ar: '', age_group: '4-6y', garment_type: 'ready', base_cost_amount: '100', list_price_net: '250', shipping_addon: '',
  });

  const loadLists = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const data = await fetchPriceLists();
      const arr = Array.isArray(data) ? data : [];
      setLists(arr);
      if (!selectedCode && arr[0]?.code) setSelectedCode(arr[0].code);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب قوائم الأسعار', 'error');
    } finally {
      setBusy(false);
    }
  }, [authorized, selectedCode, showToast]);

  const loadCatalog = useCallback(async (code) => {
    if (!authorized || !code) { setCatalog(null); return; }
    try {
      const res = await fetchKsaCatalog(code);
      setCatalog(res);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر جلب بنود القائمة', 'error');
    }
  }, [authorized, showToast]);

  useEffect(() => { loadLists(); }, [loadLists]);
  useEffect(() => { if (selectedCode) loadCatalog(selectedCode); }, [selectedCode, loadCatalog]);

  const handleSaveList = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const saved = await savePriceList(plForm);
      if (showToast) showToast(`تم حفظ قائمة الأسعار (${saved.code}) بنجاح`);
      setSelectedCode(saved.code);
      await loadLists();
      await loadCatalog(saved.code);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر حفظ القائمة', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveItem = async (e) => {
    e.preventDefault();
    const activeList = lists.find((x) => x.code === selectedCode);
    if (!activeList) return showToast && showToast('يرجى اختيار قائمة أسعار أولاً', 'error');
    setBusy(true);
    try {
      await savePriceListItem(activeList.id, {
        ...itemForm,
        shipping_addon: itemForm.shipping_addon === '' ? undefined : itemForm.shipping_addon,
      });
      if (showToast) showToast('تم احتساب الضريبة والجمارك وحفظ تسعيرة الصنف بنجاح');
      await loadCatalog(activeList.code);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر حفظ الصنف', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handlePickProduct = (pid) => {
    const prod = products.find((p) => String(p.id || p.product_id) === String(pid));
    if (!prod) return;
    setItemForm((f) => ({
      ...f,
      sku: prod.sku || prod.code || String(prod.id || ''),
      product_name_ar: prod.name || prod.model_name || '',
      base_cost_amount: String(prod.cost_price ?? prod.cost ?? 0),
      list_price_net: String(prod.base_price ?? prod.price ?? prod.sell_price ?? 0),
    }));
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const listCols = [
    { key: 'code', header: 'الكود', mono: true },
    { key: 'name_ar', header: 'اسم القائمة' },
    { key: 'market_code', header: 'السوق', mono: true },
    { key: 'currency', header: 'العملة', mono: true },
    { key: 'tax_regime', header: 'النظام الضريبي', render: (r) => REGIME_LABELS[r.tax_regime] || r.tax_regime },
    { key: 'default_shipping_fee', header: 'الشحن الافتراضي', numeric: true, render: (r) => formatEcoNum(r.default_shipping_fee) },
    { key: 'action', header: 'عرض', render: (r) => <button type="button" onClick={() => setSelectedCode(r.code)} className="h-6 px-2.5 rounded-full text-[10.5px] font-bold bg-rose-50 text-rose-700 border border-rose-200 cursor-pointer">استعراض</button> },
  ];

  const itemCols = [
    { key: 'sku', header: 'SKU', mono: true },
    { key: 'product_name_ar', header: 'الموديل' },
    { key: 'age_group', header: 'الفئة العمرية', mono: true },
    { key: 'list_price_net', header: 'السعر الصافي', numeric: true, render: (r) => formatEcoNum(r.list_price_net) },
    { key: 'shipping_addon', header: 'الشحن', numeric: true, render: (r) => formatEcoNum(r.shipping_addon) },
    { key: 'customs_duty', header: 'الجمارك', numeric: true, render: (r) => formatEcoNum(r.customs_duty) },
    { key: 'vat_amount', header: 'الضريبة VAT', numeric: true, render: (r) => formatEcoNum(r.vat_amount) },
    { key: 'final_price_gross', header: 'السعر النهائي شامل الضريبة', numeric: true, render: (r) => formatEcoNum(r.final_price_gross) },
  ];

  const inp = 'mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';

  return (
    <div className="space-y-3" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <KpiCard label="قوائم الأسعار المسجلة" value={String(lists.length)} ltr />
        <KpiCard label="القائمة المحددة" value={selectedCode || ''} tone="rose" ltr />
        <KpiCard label="أصناف الكتالوج النشطة" value={String(catalog?.item_count || 0)} tone="emerald" ltr />
      </div>

      <form onSubmit={handleSaveList} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2">
        <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">إنشاء / تحديث قائمة أسعار (السعودية SAR / اليمن YER)</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2 items-end text-[11px] font-bold">
          <label>الكود<input value={plForm.code} onChange={(e) => setPlForm({ ...plForm, code: e.target.value })} className={`${inp} font-mono`} required /></label>
          <label className="col-span-2">الاسم<input value={plForm.name_ar} onChange={(e) => setPlForm({ ...plForm, name_ar: e.target.value })} className={inp} required /></label>
          <label>السوق<select value={plForm.market_code} onChange={(e) => setPlForm({ ...plForm, market_code: e.target.value })} className={inp}><option value="SA">SA</option><option value="YE">YE</option></select></label>
          <label>العملة<select value={plForm.currency} onChange={(e) => setPlForm({ ...plForm, currency: e.target.value })} className={inp}><option value="SAR">SAR</option><option value="YER">YER</option><option value="USD">USD</option></select></label>
          <label>الضريبة<select value={plForm.tax_regime} onChange={(e) => setPlForm({ ...plForm, tax_regime: e.target.value })} className={inp}><option value="SA_LOCAL_15">SA 15%</option><option value="EXPORT_0">EXPORT 0%</option><option value="YE_EXEMPT_0">YE 0%</option></select></label>
          <label>شحن افتراضي<input type="number" step="0.01" value={plForm.default_shipping_fee} onChange={(e) => setPlForm({ ...plForm, default_shipping_fee: e.target.value })} className={`${inp} font-mono`} /></label>
          <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">حفظ القائمة</button>
        </div>
      </form>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto">
        <DataTable columns={listCols} rows={lists} rowKey="id" emptyMessage="لا توجد قوائم أسعار عابرة للحدود بعد" />
      </div>

      {selectedCode && (
        <div className="space-y-2.5">
          <form onSubmit={handleSaveItem} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-extrabold text-slate-800 dark:text-slate-100">تسعير موديل ضمن القائمة ({selectedCode})</span>
              <select onChange={(e) => handlePickProduct(e.target.value)} defaultValue="" className="h-7 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-[11px]">
                <option value="">تعبئة سريعة من كتالوج الموديلات...</option>
                {products.slice(0, 80).map((p) => <option key={p.id || p.sku} value={p.id || p.product_id}>{p.name || p.model_name} ({p.sku || p.id})</option>)}
              </select>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 items-end text-[11px] font-bold">
              <label>SKU<input value={itemForm.sku} onChange={(e) => setItemForm({ ...itemForm, sku: e.target.value })} className={`${inp} font-mono`} required /></label>
              <label className="col-span-2">اسم الموديل<input value={itemForm.product_name_ar} onChange={(e) => setItemForm({ ...itemForm, product_name_ar: e.target.value })} className={inp} required /></label>
              <label>الفئة العمرية<input value={itemForm.age_group} onChange={(e) => setItemForm({ ...itemForm, age_group: e.target.value })} className={`${inp} font-mono`} /></label>
              <label>التكلفة<input type="number" step="0.01" value={itemForm.base_cost_amount} onChange={(e) => setItemForm({ ...itemForm, base_cost_amount: e.target.value })} className={`${inp} font-mono`} /></label>
              <label>السعر الصافي<input type="number" step="0.01" value={itemForm.list_price_net} onChange={(e) => setItemForm({ ...itemForm, list_price_net: e.target.value })} className={`${inp} font-mono`} required /></label>
              <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer disabled:opacity-50">حساب وحفظ</button>
            </div>
          </form>
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto">
            <DataTable columns={itemCols} rows={catalog?.items || []} rowKey="id" emptyMessage="لا توجد أصناف مسعّرة داخل هذه القائمة" />
          </div>
        </div>
      )}
    </div>
  );
}

export default KsaPricingWorkspace;
