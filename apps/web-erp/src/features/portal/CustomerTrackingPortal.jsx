// CustomerTrackingPortal.jsx  Mobile-First RTL Zero-Leak Customer Order Tracking Portal (CSS Grid, <= 200L)

import React, { useEffect, useState } from 'react';
import { fetchPublicOrderTracking } from '../../services/api/portalTrackApi.js';

const SHIPMENT_STEPS = [
  { key: 'CREATED', label: 'تم إنشاء البوليصة' },
  { key: 'PICKED_UP', label: 'تم الاستلام من المشغل' },
  { key: 'IN_TRANSIT', label: 'في الطريق إليكِ' },
  { key: 'DELIVERED', label: 'تم التسليم بنجاح' },
];

export function CustomerTrackingPortal({ token }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError('');
    fetchPublicOrderTracking(token)
      .then((res) => { if (alive) setData(res); })
      .catch((err) => { if (alive) setError(err?.message || 'تعذر تحميل حالة الطلب'); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [token]);

  if (loading) {
    return (
      <div dir="rtl" className="min-h-screen bg-slate-50 flex items-center justify-center p-6 text-slate-700">
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6 w-full max-w-md text-center">
          جاري تحميل تفاصيل طلبكِ...
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div dir="rtl" className="min-h-screen bg-slate-50 flex items-center justify-center p-6 text-slate-800">
        <div className="bg-white rounded-2xl shadow-sm border border-rose-200 p-6 w-full max-w-md text-center space-y-2">
          <h1 className="text-lg font-bold text-rose-700">تعذر عرض الطلب</h1>
          <p className="text-sm text-slate-600">{error || 'الرابط غير صالح أو منتهي الصلاحية.'}</p>
        </div>
      </div>
    );
  }

  const activeShipIdx = data.shipment
    ? SHIPMENT_STEPS.findIndex((s) => s.key === data.shipment.status)
    : -1;

  return (
    <div dir="rtl" className="min-h-screen bg-gradient-to-b from-rose-50/60 to-slate-50 py-6 px-4 text-slate-800">
      <div className="max-w-lg mx-auto grid gap-4">
        <header className="bg-white rounded-2xl shadow-sm border border-rose-100 p-5 grid gap-1">
          <div className="text-xs font-semibold text-rose-600">{data.brand_name}</div>
          <h1 className="text-xl font-bold">مرحباً {data.customer_greeting}</h1>
          <p className="text-sm text-slate-600">
            طلب رقم <span className="font-mono font-semibold text-slate-900">{data.order_no}</span>
            {data.delivery_date ? `  موعد التسليم المتوقع: ${data.delivery_date}` : ''}
          </p>
        </header>

        <section className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 grid grid-cols-3 gap-3 text-center">
          <div className="bg-slate-50 rounded-xl p-3">
            <div className="text-xs text-slate-500">الإجمالي</div>
            <div className="font-bold text-sm mt-1">{data.total_amount} {data.currency}</div>
          </div>
          <div className="bg-emerald-50 rounded-xl p-3">
            <div className="text-xs text-emerald-700">المدفوع</div>
            <div className="font-bold text-sm text-emerald-800 mt-1">{data.paid_amount} {data.currency}</div>
          </div>
          <div className="bg-amber-50 rounded-xl p-3">
            <div className="text-xs text-amber-700">المتبقي</div>
            <div className="font-bold text-sm text-amber-800 mt-1">{data.remaining_amount} {data.currency}</div>
          </div>
        </section>

        {data.show_fitting_stage && Array.isArray(data.stages) && data.stages.length > 0 && (
          <section className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 grid gap-3">
            <h2 className="font-bold text-base">مراحل التفصيل والقياس</h2>
            <div className="grid gap-2">
              {data.stages.map((st, idx) => (
                <div key={`${st.stage_name}-${idx}`} className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-sm">
                  <span className="font-medium">{st.stage_name}</span>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-white border border-slate-200">{st.status}</span>
                </div>
              ))}
            </div>
          </section>
        )}

        {data.shipment && (
          <section className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 grid gap-3">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-base">تتبع الشحنة ({data.shipment.carrier_name})</h2>
              <span className="text-xs font-mono text-slate-600">{data.shipment.tracking_no}</span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {SHIPMENT_STEPS.map((step, i) => {
                const done = activeShipIdx >= i;
                return (
                  <div
                    key={step.key}
                    className={`rounded-xl px-3 py-2 text-xs font-medium border ${
                      done ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-slate-50 border-slate-200 text-slate-500'
                    }`}
                  >
                    {step.label}
                  </div>
                );
              })}
            </div>
            {data.shipment.waybill_url && (
              <a
                href={data.shipment.waybill_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-center text-xs font-semibold text-rose-700 bg-rose-50 rounded-xl py-2"
              >
                فتح صفحة التتبع لدى شركة الشحن
              </a>
            )}
          </section>
        )}

        {data.invoice && (
          <section className="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 grid gap-1 text-sm">
            <h2 className="font-bold text-base">الفاتورة الإلكترونية (ZATCA)</h2>
            <p className="text-xs text-slate-600">حالة الفاتورة: {data.invoice.zatca_status}</p>
            <p className="text-xs font-mono text-slate-500 break-all">{data.invoice.invoice_uuid}</p>
          </section>
        )}

        {data.whatsapp_url && (
          <a
            href={data.whatsapp_url}
            target="_blank"
            rel="noopener noreferrer"
            className="bg-emerald-600 text-white font-bold text-sm text-center rounded-2xl py-3.5 shadow-sm"
          >
            تواصلي معنا عبر واتساب
          </a>
        )}
      </div>
    </div>
  );
}
