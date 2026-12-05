import { apiFetch } from '../services/api/apiClient.js';
import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { fixedAssetsAPI } from '../services/api/fixedAssetsApi.js';
import { FixedAssetModals } from './fixedAssets/components/FixedAssetModals.jsx';
import { CurrencyService } from '../services/currencyService.js';

const STATUS_META = {
  Active: { label: 'نشط (قيد الإهلاك)', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800' },
  Fully_Depreciated: { label: 'مهلك بالكامل', cls: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800' },
  Disposed: { label: 'مستبعد / مباع', cls: 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700' },
};

export function FixedAssets({ accounts = [], setAccounts, setJournal, showToast, currency }) {
  const [assets, setAssets] = useState([]);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [modalMode, setModalMode] = useState(null);
  const [selectedAsset, setSelectedAsset] = useState(null);

  const currCode = CurrencyService.normalizeCode(currency || 'YER');
  const fmt = (n) => Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const loadAssets = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await fixedAssetsAPI.list();
      setAssets(rows);
    } catch (err) {
      showToast && showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => { loadAssets(); }, [loadAssets]);

  const handleCompleted = useCallback(async () => {
    await loadAssets();
    if (setAccounts) {
      apiFetch('/api/accounts/list').then((r) => r.json()).then((j) => { if (j?.success && Array.isArray(j.data)) setAccounts(j.data); }).catch(() => {});
    }
    if (setJournal) {
      apiFetch('/api/journal').then((r) => r.json()).then((j) => { if (j?.success && Array.isArray(j.data)) setJournal(j.data); }).catch(() => {});
    }
  }, [loadAssets, setAccounts, setJournal]);

  const filtered = useMemo(() => (
    statusFilter === 'ALL' ? assets : assets.filter((a) => a.status === statusFilter)
  ), [assets, statusFilter]);

  const kpis = useMemo(() => {
    const activeOnes = assets.filter((a) => a.status !== 'Disposed');
    const cost = activeOnes.reduce((s, a) => s + (parseFloat(a.base_cost) || 0), 0);
    const accum = activeOnes.reduce((s, a) => s + (parseFloat(a.accumulated_depreciation) || 0), 0);
    const nbv = activeOnes.reduce((s, a) => s + (parseFloat(a.net_book_value) || 0), 0);
    return { count: activeOnes.length, cost, accum, nbv };
  }, [assets]);

  const kpiCard = 'lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] px-3.5 py-2.5 min-h-[64px] flex items-center justify-between gap-2';

  return (
    <div className="space-y-3 animate-fadeIn text-right select-none pb-8" dir="rtl">
      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-extrabold text-slate-900 dark:text-white">سجل الأصول الثابتة والإهلاك الشهري (IAS 16)</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">إدارة ماكينات وتجهيزات المعمل، الإهلاك بالقسط الثابت، وعمليات الاستبعاد والبيع بربح أو خسارة</p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <button type="button" onClick={() => { setSelectedAsset(null); setModalMode('depreciate'); }} className="h-9 px-4 rounded-full text-xs font-bold border border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800 cursor-pointer">
            تشغيل الإهلاك الشهري
          </button>
          <button type="button" onClick={() => { setSelectedAsset(null); setModalMode('acquire'); }} className="lp-brand-cta h-9 px-4 rounded-full text-xs font-bold text-white cursor-pointer">
            + اقتناء أصل ثابت
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        <div className={kpiCard}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">الأصول القائمة</span><span className="font-mono font-extrabold text-sm text-slate-900 dark:text-white">{kpis.count} أصل</span></div>
        <div className={kpiCard}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">التكلفة التاريخية (106)</span><span dir="ltr" className="font-mono font-extrabold text-sm text-sky-700 dark:text-sky-400">{fmt(kpis.cost)} {currCode}</span></div>
        <div className={kpiCard}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">مجمع الإهلاك (108)</span><span dir="ltr" className="font-mono font-extrabold text-sm text-amber-700 dark:text-amber-400">{fmt(kpis.accum)} {currCode}</span></div>
        <div className={kpiCard}><span className="text-xs font-bold text-slate-600 dark:text-slate-300">صافي القيمة الدفترية</span><span dir="ltr" className="font-mono font-extrabold text-sm text-emerald-700 dark:text-emerald-400">{fmt(kpis.nbv)} {currCode}</span></div>
      </div>

      <div className="lp-crm-portal-card rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38]/90 shadow-xs overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 flex-wrap">
            {[['ALL', 'الكل'], ['Active', 'نشط'], ['Fully_Depreciated', 'مهلك بالكامل'], ['Disposed', 'مستبعد']].map(([key, lbl]) => (
              <button key={key} type="button" onClick={() => setStatusFilter(key)} className={`h-7 px-3 rounded-full text-[11px] font-bold border cursor-pointer ${statusFilter === key ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-600 dark:text-white dark:border-pink-500' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'}`}>
                {lbl}
              </button>
            ))}
          </div>
          <button type="button" onClick={loadAssets} className="h-7 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 cursor-pointer">
            {loading ? 'جاري التحديث...' : 'تحديث السجل'}
          </button>
        </div>

        <div className="overflow-x-auto custom-scrollbar">
          {filtered.length === 0 ? (
            <div className="text-center py-12 text-xs font-bold text-slate-500 dark:text-slate-400">
              {loading ? 'جاري تحميل سجل الأصول الثابتة...' : 'لا توجد أصول ثابتة مسجلة حالياً  اضغط "+ اقتناء أصل ثابت" للبدء'}
            </div>
          ) : (
            <table className="w-full text-[11.5px] text-right border-collapse min-w-[920px]">
              <thead>
                <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                  <th className="px-3 py-2">الكود والاسم</th>
                  <th className="px-3 py-2 text-center">تاريخ الاقتناء</th>
                  <th className="px-3 py-2 text-left font-mono">التكلفة</th>
                  <th className="px-3 py-2 text-left font-mono">التخريدية</th>
                  <th className="px-3 py-2 text-left font-mono">مجمع الإهلاك</th>
                  <th className="px-3 py-2 text-left font-mono">القيمة الدفترية</th>
                  <th className="px-3 py-2 text-center">الأشهر</th>
                  <th className="px-3 py-2 text-center">الحالة</th>
                  <th className="px-3 py-2 text-center">الإجراءات</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80">
                {filtered.map((a) => {
                  const st = STATUS_META[a.status] || STATUS_META.Active;
                  return (
                    <tr key={a.id} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                      <td className="px-3 py-2">
                        <div className="font-mono font-bold text-xs" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{a.asset_code}</div>
                        <div className="font-bold text-slate-900 dark:text-white">{a.name}</div>
                        <div className="text-[10px] text-slate-400">{a.category}</div>
                      </td>
                      <td className="px-3 py-2 text-center font-mono text-slate-500">{String(a.acquisition_date || '').slice(0, 10)}</td>
                      <td dir="ltr" className="px-3 py-2 text-left font-mono font-bold text-slate-900 dark:text-white">{fmt(a.base_cost)}</td>
                      <td dir="ltr" className="px-3 py-2 text-left font-mono text-slate-500">{fmt(a.base_salvage_value)}</td>
                      <td dir="ltr" className="px-3 py-2 text-left font-mono font-bold text-amber-700 dark:text-amber-400">{fmt(a.accumulated_depreciation)}</td>
                      <td dir="ltr" className="px-3 py-2 text-left font-mono font-extrabold text-emerald-700 dark:text-emerald-400">{fmt(a.net_book_value)}</td>
                      <td className="px-3 py-2 text-center font-mono">{a.posted_months || 0} / {a.useful_life_months}</td>
                      <td className="px-3 py-2 text-center">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${st.cls}`}>{st.label}</span>
                        {a.status === 'Disposed' && a.disposal_gain_loss !== null && (
                          <div dir="ltr" className={`font-mono text-[10px] font-bold mt-0.5 ${Number(a.disposal_gain_loss) >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                            {Number(a.disposal_gain_loss) >= 0 ? '+' : ''}{fmt(a.disposal_gain_loss)}
                          </div>
                        )}
                      </td>
                      <td className="px-3 py-2 text-center whitespace-nowrap">
                        {a.status !== 'Disposed' ? (
                          <div className="flex items-center justify-center gap-1.5">
                            {a.status === 'Active' && (
                              <button type="button" onClick={() => { setSelectedAsset(a); setModalMode('depreciate'); }} className="px-2.5 py-1 rounded-full text-[10.5px] font-bold bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800 cursor-pointer">إهلاك</button>
                            )}
                            <button type="button" onClick={() => { setSelectedAsset(a); setModalMode('dispose'); }} className="px-2.5 py-1 rounded-full text-[10.5px] font-bold bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800 cursor-pointer">بيع / استبعاد</button>
                          </div>
                        ) : <span className="text-[10.5px] text-slate-400">مقفل</span>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <FixedAssetModals modalMode={modalMode} selectedAsset={selectedAsset} accounts={accounts} onClose={() => setModalMode(null)} onCompleted={handleCompleted} showToast={showToast} />
    </div>
  );
}
export default FixedAssets;
