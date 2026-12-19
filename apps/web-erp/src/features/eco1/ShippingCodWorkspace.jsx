import React, { useCallback, useEffect, useState } from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import KpiCard from '../../components/ui/KpiCard.jsx';
import { resolveRoleFlags } from '../../config/rbac.js';
import {
  fetchCodBatches, fetchShipments, fetchShippingCarriers, formatEcoNum,
  getActiveStoredUser, issueOrderTrackingToken,
} from '../../services/api/eco1Api.js';
import { CarrierUpsertForm, CodBatchSettleForm, ShipmentCreateForm } from './ShippingCodForms.jsx';

const TABS = [
  { id: 'shipments', label: 'الشحنات وبوالص التوصيل' },
  { id: 'batches', label: 'تسويات COD البنكية' },
  { id: 'carriers', label: 'شركات الشحن والربط' },
];

const STATUS_BADGE = {
  CREATED: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
  PICKED_UP: 'bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-200',
  IN_TRANSIT: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-200',
  DELIVERED: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200',
  RTO: 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-200',
};

export function ShippingCodWorkspace({ orders = [], currentUser, showToast }) {
  const { isAdmin, isAccountant } = resolveRoleFlags(getActiveStoredUser(currentUser)?.role);
  const authorized = isAdmin || isAccountant;

  const [tab, setTab] = useState('shipments');
  const [busy, setBusy] = useState(false);
  const [carriers, setCarriers] = useState([]);
  const [shipments, setShipments] = useState([]);
  const [batches, setBatches] = useState([]);

  const loadAll = useCallback(async () => {
    if (!authorized) return;
    setBusy(true);
    try {
      const [cRes, sRes, bRes] = await Promise.all([fetchShippingCarriers(), fetchShipments({ limit: 150 }), fetchCodBatches()]);
      setCarriers(Array.isArray(cRes) ? cRes : []);
      setShipments(Array.isArray(sRes) ? sRes : []);
      setBatches(Array.isArray(bRes) ? bRes : []);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تحميل بيانات الشحن وCOD', 'error');
    } finally { setBusy(false); }
  }, [authorized, showToast]);

  useEffect(() => { loadAll(); }, [loadAll]);

  const copyTrackingLink = async (orderId) => {
    try {
      const res = await issueOrderTrackingToken(String(orderId), 30);
      const url = `${window.location.origin}/track/${res.token}`;
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(url).catch(() => {});
      if (showToast) showToast('تم إصدار ونسخ رابط تتبّع العميلة بنجاح');
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر إصدار رابط التتبّع', 'error');
    }
  };

  if (!authorized) {
    return <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-rose-200 text-center text-xs font-bold text-rose-600">وصول محصور بالإدارة والمحاسبة فقط.</div>;
  }

  const openCodSum = shipments.filter((s) => s.is_cod && s.status === 'DELIVERED' && !s.settled_at).reduce((acc, s) => acc + Number(s.cod_amount || 0), 0);
  const settledSum = batches.reduce((acc, b) => acc + Number(b.net_bank_amount || 0), 0);

  const shipCols = [
    { key: 'tracking_no', header: 'رقم التتبع', mono: true },
    { key: 'order_id', header: 'الطلب', mono: true },
    { key: 'carrier_name_ar', header: 'الشركة' },
    { key: 'status', header: 'الحالة', render: (r) => <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${STATUS_BADGE[r.status] || ''}`}>{r.status}</span> },
    { key: 'cod_amount', header: 'COD', numeric: true, render: (r) => `${formatEcoNum(r.cod_amount)} ${r.currency}` },
    { key: 'shipping_fee', header: 'الشحن', numeric: true, render: (r) => formatEcoNum(r.shipping_fee) },
    { key: 'settled_at', header: 'التسوية', render: (r) => (r.settled_at ? 'مسوّاة' : (r.is_cod ? 'معلقة' : 'مدفوعة مسبقاً')) },
    { key: 'track_act', header: 'بوابة العميلة', render: (r) => <button type="button" onClick={() => copyTrackingLink(r.order_id)} className="h-6 px-2.5 rounded-full text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200 cursor-pointer">رابط تتبّع</button> },
  ];

  const carrierCols = [
    { key: 'code', header: 'الكود', mono: true },
    { key: 'name_ar', header: 'اسم الشركة' },
    { key: 'adapter_type', header: 'الربط', mono: true },
    { key: 'default_fee', header: 'الرسوم الافتراضية', numeric: true, render: (r) => `${formatEcoNum(r.default_fee)} ${r.currency}` },
    { key: 'has_webhook_secret', header: 'توقيع HMAC', render: (r) => (r.has_webhook_secret ? 'مفعّل' : 'غير مضبوط') },
    { key: 'is_active', header: 'الحالة', render: (r) => (r.is_active ? 'نشطة' : 'متوقفة') },
  ];

  const batchCols = [
    { key: 'batch_no', header: 'رقم الدفعة', mono: true },
    { key: 'carrier_name_ar', header: 'الشركة' },
    { key: 'settlement_date', header: 'التاريخ', mono: true },
    { key: 'shipment_count', header: 'الشحنات', numeric: true },
    { key: 'total_cod_collected', header: 'إجمالي COD', numeric: true, render: (r) => formatEcoNum(r.total_cod_collected) },
    { key: 'total_shipping_fees', header: 'رسوم الشحن', numeric: true, render: (r) => formatEcoNum(r.total_shipping_fees) },
    { key: 'net_bank_amount', header: 'صافي البنك', numeric: true, render: (r) => `${formatEcoNum(r.net_bank_amount)} ${r.currency}` },
    { key: 'bank_reference', header: 'مرجع البنك', mono: true },
  ];

  return (
    <div className="space-y-3" dir="rtl">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
        <KpiCard label="شركات الشحن" value={String(carriers.length)} ltr />
        <KpiCard label="إجمالي الشحنات" value={String(shipments.length)} tone="sky" ltr />
        <KpiCard label="COD معلّق للتسوية" value={formatEcoNum(openCodSum)} tone="amber" ltr />
        <KpiCard label="صافي دفعات COD المحوّلة" value={formatEcoNum(settledSum)} tone="emerald" ltr />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {TABS.map((t) => (
            <button key={t.id} type="button" onClick={() => setTab(t.id)} className={`h-8 px-3.5 rounded-full text-[11px] font-bold border transition cursor-pointer ${tab === t.id ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'}`}>
              {t.label}
            </button>
          ))}
        </div>
        <button type="button" disabled={busy} onClick={loadAll} className="h-8 px-3 rounded-full text-[11px] font-bold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 cursor-pointer">
          {busy ? 'تحديث...' : 'تحديث'}
        </button>
      </div>

      {tab === 'shipments' && (
        <div className="space-y-2.5">
          <ShipmentCreateForm orders={orders} carriers={carriers} busy={busy} setBusy={setBusy} onDone={loadAll} showToast={showToast} />
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto">
            <DataTable columns={shipCols} rows={shipments} rowKey="id" emptyMessage="لا توجد شحنات مسجلة بعد" />
          </div>
        </div>
      )}

      {tab === 'batches' && (
        <div className="space-y-2.5">
          <CodBatchSettleForm carriers={carriers} shipments={shipments} busy={busy} setBusy={setBusy} onDone={loadAll} showToast={showToast} />
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto">
            <DataTable columns={batchCols} rows={batches} rowKey="id" emptyMessage="لا توجد دفعات تسوية COD مرحّلة بعد" />
          </div>
        </div>
      )}

      {tab === 'carriers' && (
        <div className="space-y-2.5">
          <CarrierUpsertForm busy={busy} setBusy={setBusy} onDone={loadAll} showToast={showToast} />
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto">
            <DataTable columns={carrierCols} rows={carriers} rowKey="id" emptyMessage="لا توجد شركات شحن مسجلة بعد" />
          </div>
        </div>
      )}
    </div>
  );
}

export default ShippingCodWorkspace;
