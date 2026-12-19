import React, { useCallback, useEffect, useState } from 'react';
import KpiCard from '../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../config/rbac.js';
import {
  fetchBiAnomalies,
  fetchBiCapacity,
  fetchBiExecutiveSummary,
  fetchBiExportCsv,
  fetchBiInventoryForecast,
  fetchBiProfitability,
  formatBiNum,
  triggerBiAnomalyScan,
} from '../../services/api/biApi.js';
import { BiProfitabilityCapacityPanel } from './BiProfitabilityCapacityPanel.jsx';
import { BiInventoryAnomaliesPanel } from './BiInventoryAnomaliesPanel.jsx';

const SUB_TABS = [
  { id: 'profitability', label: 'اقتصاديات الوحدة والربحية' },
  { id: 'capacity', label: 'طاقة المعمل وموعد التسليم' },
  { id: 'inventory', label: 'تنبؤات المخزون (ABC/XYZ)' },
  { id: 'anomalies', label: 'رادار الشذوذ المالي' },
];

const CAP_TONES = { CONGESTED: 'rose', ELEVATED: 'amber', HEALTHY: 'teal' };

export function ExecutiveCockpitView({ currentUser, dateRange, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(currentUser?.role);
  const authorized = isAdmin || isAccountant;

  const [subTab, setSubTab] = useState('profitability');
  const [groupBy, setGroupBy] = useState('model');
  const [loading, setLoading] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [summary, setSummary] = useState(null);
  const [profitability, setProfitability] = useState(null);
  const [capacity, setCapacity] = useState(null);
  const [inventoryForecast, setInventoryForecast] = useState(null);
  const [anomalies, setAnomalies] = useState([]);

  const loadAll = useCallback(async () => {
    if (!authorized) return;
    setLoading(true);
    const params = { start_date: dateRange?.start || '', end_date: dateRange?.end || '' };
    try {
      const [sumRes, profRes, capRes, invRes, anomRes] = await Promise.all([
        fetchBiExecutiveSummary(params),
        fetchBiProfitability({ ...params, group_by: groupBy }),
        fetchBiCapacity(14),
        fetchBiInventoryForecast({}),
        fetchBiAnomalies('OPEN'),
      ]);
      setSummary(sumRes);
      setProfitability(profRes);
      setCapacity(capRes);
      setInventoryForecast(invRes);
      setAnomalies(anomRes?.alerts || []);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تحميل لوحة ذكاء الأعمال', 'error');
    } finally {
      setLoading(false);
    }
  }, [authorized, dateRange?.start, dateRange?.end, groupBy, showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleScan = async () => {
    setScanning(true);
    try {
      const res = await triggerBiAnomalyScan(30);
      if (showToast) showToast(`اكتمل الفحص: تم رصد ${res?.detected_count ?? 0} تنبيهات`, 'success');
      await loadAll();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تشغيل فحص الشذوذ', 'error');
    } finally {
      setScanning(false);
    }
  };

  const handleExportCsv = async () => {
    try {
      const csvText = await fetchBiExportCsv(subTab, { start_date: dateRange?.start || '', end_date: dateRange?.end || '', group_by: groupBy });
      const blob = new Blob([`\uFEFF${csvText}`], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `lp_bi_${subTab}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تصدير CSV', 'error');
    }
  };

  if (!authorized) {
    return (
      <div className="p-6 rounded-[20px] bg-white dark:bg-[#111C38] border border-rose-200 dark:border-rose-900 text-center text-sm font-bold text-rose-600" dir="rtl">
        وصول محصور بالإدارة والمحاسبة فقط (Admin / Accountant).
      </div>
    );
  }

  const p = summary?.profitability || {};
  const l = summary?.liquidity || {};
  const c = summary?.capacity || {};
  const a = summary?.alerts || {};
  const alertTotal = Number(a.reorder_alerts_count || 0) + Number(a.open_anomalies_count || 0);

  return (
    <div className="space-y-3" dir="rtl">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        <KpiCard variant="detailed" label="صافي الربح الحقيقي (Unit Economics)" value={formatBiNum(p.true_net_profit)} tone={Number(p.true_net_profit || 0) >= 0 ? 'emerald' : 'rose'} ltr footer={<span>الهامش: {formatBiNum(p.net_margin_pct)}% | مطابقة GL: {p.is_reconciled ? '0.00' : formatBiNum(p.gl_unexplained_diff)}</span>} />
        <KpiCard variant="detailed" label="السيولة المتاحة مقابل الالتزامات" value={formatBiNum(l.available_liquidity)} tone="sky" ltr footer={<span>التزامات: {formatBiNum(l.upcoming_obligations)} | COD: {formatBiNum(l.cod_pending)}</span>} />
        <KpiCard variant="detailed" label="إشغال طاقة المعمل" value={`${formatBiNum(c.utilization_pct)}%`} tone={CAP_TONES[c.capacity_status] || 'teal'} ltr footer={<span>أقرب تسليم: {c.next_promised_date || ''} | الاختناق: {c.bottleneck_stage || ''}</span>} />
        <KpiCard variant="detailed" label="تنبيهات المخزون والشذوذ" value={`${alertTotal}`} tone={alertTotal > 0 ? 'amber' : 'emerald'} ltr footer={<span>إعادة طلب: {a.reorder_alerts_count || 0} | راكد: {a.dead_stock_count || 0} | شذوذ: {a.open_anomalies_count || 0}</span>} />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-[18px] p-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          {SUB_TABS.map((t) => (
            <button key={t.id} type="button" onClick={() => setSubTab(t.id)} className={`h-8 px-3.5 rounded-full text-[11px] font-bold border transition cursor-pointer ${subTab === t.id ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'}`}>
              {t.label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={loadAll} disabled={loading} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 cursor-pointer">
            {loading ? 'تحديث...' : 'تحديث المؤشرات'}
          </button>
          <button type="button" onClick={handleExportCsv} className="h-8 px-3 rounded-full text-[11px] font-bold border border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 cursor-pointer">
            تصدير CSV آمن
          </button>
        </div>
      </div>

      {(subTab === 'profitability' || subTab === 'capacity') ? (
        <BiProfitabilityCapacityPanel mode={subTab} profitability={profitability} capacity={capacity} groupBy={groupBy} onGroupByChange={setGroupBy} onNotify={showToast} />
      ) : (
        <BiInventoryAnomaliesPanel mode={subTab} inventoryForecast={inventoryForecast} anomalies={anomalies} scanning={scanning} onTriggerScan={handleScan} />
      )}
    </div>
  );
}

export default ExecutiveCockpitView;
