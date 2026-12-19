import React, { useState } from 'react';
import { createShipmentOrder, saveShippingCarrier, settleCodBatch } from '../../services/api/eco1Api.js';

const INP = 'mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';

export function CarrierUpsertForm({ busy, setBusy, onDone, showToast }) {
  const [f, setF] = useState({ code: '', name_ar: '', adapter_type: 'smsa', default_fee: '25', currency: 'SAR', webhook_secret: '', is_active: true });
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = { ...f };
      if (!payload.webhook_secret) delete payload.webhook_secret;
      const res = await saveShippingCarrier(payload);
      if (showToast) showToast(`تم حفظ شركة الشحن (${res.name_ar}) بنجاح`);
      setF((p) => ({ ...p, webhook_secret: '' }));
      await onDone();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر حفظ شركة الشحن', 'error');
    } finally { setBusy(false); }
  };
  return (
    <form onSubmit={submit} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2" dir="rtl">
      <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">إضافة / تحديث شركة شحن (Webhook Secret مشفّر AES-GCM)</div>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 items-end text-[11px] font-bold">
        <label>الكود<input value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} placeholder="smsa-ksa" className={`${INP} font-mono`} required /></label>
        <label className="col-span-2">الاسم<input value={f.name_ar} onChange={(e) => setF({ ...f, name_ar: e.target.value })} placeholder="سمسا السريع" className={INP} required /></label>
        <label>الربط<select value={f.adapter_type} onChange={(e) => setF({ ...f, adapter_type: e.target.value })} className={INP}><option value="smsa">SMSA</option><option value="aramex">Aramex</option><option value="jt">J&amp;T</option><option value="local">مندوب محلي</option></select></label>
        <label>الرسوم<input type="number" step="0.01" value={f.default_fee} onChange={(e) => setF({ ...f, default_fee: e.target.value })} className={`${INP} font-mono`} /></label>
        <label>العملة<select value={f.currency} onChange={(e) => setF({ ...f, currency: e.target.value })} className={INP}><option value="SAR">SAR</option><option value="YER">YER</option><option value="USD">USD</option></select></label>
        <label>سر Webhook<input type="password" value={f.webhook_secret} onChange={(e) => setF({ ...f, webhook_secret: e.target.value })} placeholder="اختياري" className={`${INP} font-mono`} /></label>
      </div>
      <div className="flex justify-end">
        <button type="submit" disabled={busy} className="h-8 px-4 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">حفظ الشركة</button>
      </div>
    </form>
  );
}

export function ShipmentCreateForm({ orders = [], carriers = [], busy, setBusy, onDone, showToast }) {
  const [f, setF] = useState({ order_id: '', carrier_id: '', garment_type: 'ready', is_cod: true, cod_amount: '0', shipping_fee: '', rto_fee: '', currency: 'SAR' });
  const pickOrder = (oid) => {
    const ord = orders.find((o) => String(o.id) === String(oid));
    const rem = ord ? Math.max(0, Number(ord.total ?? ord.total_amount ?? 0) - Number(ord.paid ?? ord.paid_amount ?? 0)) : 0;
    setF((p) => ({ ...p, order_id: oid, cod_amount: String(rem || 0), currency: ord?.currency || p.currency }));
  };
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = {
        order_id: f.order_id, carrier_id: Number(f.carrier_id), garment_type: f.garment_type,
        is_cod: Boolean(f.is_cod), cod_amount: f.cod_amount || '0', currency: f.currency,
      };
      if (f.shipping_fee !== '') payload.shipping_fee = f.shipping_fee;
      if (f.rto_fee !== '') payload.rto_fee = f.rto_fee;
      const res = await createShipmentOrder(payload);
      if (showToast) showToast(`تم إصدار الشحنة بنجاح (${res.tracking_no})`);
      await onDone();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر إنشاء الشحنة', 'error');
    } finally { setBusy(false); }
  };
  return (
    <form onSubmit={submit} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2" dir="rtl">
      <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">إنشاء بوليصة شحن جديدة</div>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2 items-end text-[11px] font-bold">
        <label className="col-span-2">الطلب
          <select value={f.order_id} onChange={(e) => pickOrder(e.target.value)} className={INP} required>
            <option value="">اختر الطلب...</option>
            {orders.slice(0, 120).map((o) => <option key={o.id} value={o.id}>{o.order_no || o.id}  {o.customer_name || ''}</option>)}
          </select>
        </label>
        <label className="col-span-2">شركة الشحن
          <select value={f.carrier_id} onChange={(e) => setF({ ...f, carrier_id: e.target.value })} className={INP} required>
            <option value="">اختر الشركة...</option>
            {carriers.map((c) => <option key={c.id} value={c.id}>{c.name_ar} ({c.currency})</option>)}
          </select>
        </label>
        <label>النوع<select value={f.garment_type} onChange={(e) => setF({ ...f, garment_type: e.target.value })} className={INP}><option value="ready">جاهز</option><option value="atelier">تفصيل</option></select></label>
        <label>مبلغ COD<input type="number" step="0.01" value={f.cod_amount} onChange={(e) => setF({ ...f, cod_amount: e.target.value })} className={`${INP} font-mono`} /></label>
        <label>رسوم الشحن<input type="number" step="0.01" value={f.shipping_fee} onChange={(e) => setF({ ...f, shipping_fee: e.target.value })} placeholder="افتراضي" className={`${INP} font-mono`} /></label>
        <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">إصدار شحنة</button>
      </div>
    </form>
  );
}

export function CodBatchSettleForm({ carriers = [], shipments = [], busy, setBusy, onDone, showToast }) {
  const [carrierId, setCarrierId] = useState('');
  const [selectedIds, setSelectedIds] = useState([]);
  const [bankAccountId, setBankAccountId] = useState('102.01');
  const [bankRef, setBankRef] = useState('');

  const eligible = shipments.filter((s) => s.is_cod && s.status === 'DELIVERED' && !s.settled_at && (!carrierId || String(s.carrier_id) === String(carrierId)));
  const toggleId = (id) => setSelectedIds((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));

  const submit = async (e) => {
    e.preventDefault();
    if (!carrierId || selectedIds.length === 0) return showToast && showToast('يرجى اختيار شركة الشحن وتحديد شحنة مسلمة واحدة على الأقل', 'error');
    setBusy(true);
    try {
      const res = await settleCodBatch({ carrier_id: Number(carrierId), shipment_ids: selectedIds, bank_account_id: bankAccountId, bank_reference: bankRef });
      if (showToast) showToast(`تم ترحيل دفعة تسوية COD (${res.batch_no}) وقيد اليومية بنجاح`);
      setSelectedIds([]);
      setBankRef('');
      await onDone();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تسوية دفعة COD', 'error');
    } finally { setBusy(false); }
  };

  return (
    <form onSubmit={submit} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2.5" dir="rtl">
      <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">تسوية دفعة تحصيلات COD وترحيل القيد البنكي تلقائياً</div>
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-2 items-end text-[11px] font-bold">
        <label>شركة الشحن
          <select value={carrierId} onChange={(e) => { setCarrierId(e.target.value); setSelectedIds([]); }} className={INP} required>
            <option value="">اختر الشركة...</option>
            {carriers.map((c) => <option key={c.id} value={c.id}>{c.name_ar}</option>)}
          </select>
        </label>
        <label>حساب البنك<input value={bankAccountId} onChange={(e) => setBankAccountId(e.target.value)} className={`${INP} font-mono`} required /></label>
        <label>مرجع التحويل البنكي<input value={bankRef} onChange={(e) => setBankRef(e.target.value)} placeholder="BNK-REF-..." className={`${INP} font-mono`} /></label>
        <button type="submit" disabled={busy || selectedIds.length === 0} className="h-8 px-3 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer disabled:opacity-50">
          تسوية ({selectedIds.length}) شحنات
        </button>
      </div>
      {eligible.length > 0 ? (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {eligible.map((s) => (
            <label key={s.id} className={`px-2.5 py-1 rounded-full text-[11px] font-mono border cursor-pointer flex items-center gap-1.5 ${selectedIds.includes(s.id) ? 'bg-emerald-50 border-emerald-400 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200' : 'bg-slate-50 dark:bg-slate-800 border-slate-200 dark:border-slate-700'}`}>
              <input type="checkbox" checked={selectedIds.includes(s.id)} onChange={() => toggleId(s.id)} />
              <span>{s.tracking_no} ({s.cod_amount} {s.currency})</span>
            </label>
          ))}
        </div>
      ) : (
        <div className="text-[11px] text-slate-500">لا توجد شحنات COD مُسلّمة وغير مُسوّاة للشركة المحددة.</div>
      )}
    </form>
  );
}
