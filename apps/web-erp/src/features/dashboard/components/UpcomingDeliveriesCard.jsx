import React from 'react';

export function UpcomingDeliveriesCard({ urgentOrders = [], watchdogData = null, onSendWhatsApp = () => {}, setActiveTab = () => {} }) {
  const getStageBadge = (statusStr) => {
    const s = String(statusStr || '').toLowerCase();
    if (/cutting|قص|تجهيز/i.test(s)) return { label: 'تحضير', color: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/60' };
    if (/sewing|خياطة|تجميع/i.test(s)) return { label: 'تجميع', color: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800/60' };
    if (/embroidery|تطريز|شك/i.test(s)) return { label: 'تشطيب', color: 'bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/60 dark:text-purple-300 dark:border-purple-800/60' };
    if (/quality|جودة|فحص/i.test(s)) return { label: 'جودة', color: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800/60' };
    if (/ready|جاهز/i.test(s)) return { label: 'جاهز', color: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/60' };
    return { label: 'تشغيل', color: 'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700' };
  };
  const fittingsToday = watchdogData?.fittings_today || [];

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3.5 shadow-xs flex flex-col min-h-[340px] lg:h-[385px] overflow-hidden select-none">
      <div className="flex items-center justify-between gap-2 pb-2.5 mb-2.5 border-b border-slate-200 dark:border-slate-800 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <span className="lp-mini-medallion w-7 h-7 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
          </span>
          <h3 className="font-extrabold text-slate-900 dark:text-white text-[12.5px] truncate">مواعيد التسليم ورادار المشغل (72 ساعة)</h3>
        </div>
        <div className="flex items-center gap-1.5 font-mono text-[10.5px] shrink-0">
          {watchdogData?.urgent_count > 0 && (
            <span className="text-rose-700 bg-rose-50 border-rose-200 dark:text-rose-300 dark:bg-rose-950/70 px-2.5 py-0.5 rounded-full border dark:border-rose-800/60 font-bold">
              {watchdogData.urgent_count} حرج
            </span>
          )}
          <span className="text-slate-600 bg-slate-100 border-slate-200 dark:text-slate-300 dark:bg-slate-800 px-2.5 py-0.5 rounded-full border dark:border-slate-700 font-bold">
            {urgentOrders.length} أوامر
          </span>
        </div>
      </div>

      {fittingsToday.length > 0 && (
        <div className="flex items-center gap-1.5 pb-2.5 mb-2 border-b border-slate-200 dark:border-slate-800 shrink-0 flex-wrap">
          <span className="text-[10.5px] font-bold text-amber-700 dark:text-amber-300 shrink-0">بروفات اليوم:</span>
          {fittingsToday.slice(0, 3).map((fit) => (
            <div key={fit.id || fit.order_no} className="text-[10.5px] py-0.5 px-2.5 text-slate-800 bg-slate-50 border-slate-200 dark:text-white dark:bg-slate-800/80 border dark:border-slate-700 rounded-full flex items-center gap-1.5 shrink-0 max-w-[190px] truncate">
              <span className="font-mono text-rose-700 dark:text-pink-300 font-bold shrink-0">#{fit.order_no}</span>
              <span className="truncate font-medium">{fit.customer_name}</span>
              {fit.phone && (
                <button type="button" onClick={() => onSendWhatsApp && onSendWhatsApp(fit.phone, fit.order_no)} className="px-2 py-0.2 bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60 rounded-full text-[9.5px] font-bold cursor-pointer shrink-0">واتساب</button>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="flex-1 overflow-y-auto overflow-x-hidden custom-scrollbar rounded-xl border border-slate-200/80 dark:border-slate-800">
        <table className="w-full table-fixed text-xs">
          <colgroup><col className="w-[18%]" /><col className="w-[26%]" /><col className="w-[28%]" /><col className="w-[14%]" /><col className="w-[14%]" /></colgroup>
          <thead className="sticky top-0 bg-slate-50 dark:bg-slate-950 z-10 border-b border-slate-200 dark:border-slate-800">
            <tr className="h-8">
              {['الأمر', 'العميل', 'البند / الموديل', 'الاستحقاق', 'المرحلة'].map((h) => (
                <th key={h} className="py-1.5 px-2.5 text-right truncate text-[10.5px] font-bold text-slate-600 dark:text-slate-300">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
            {urgentOrders.length > 0 ? urgentOrders.map((o, i) => {
              const stageBadge = getStageBadge(o.production_status || o.status || '');
              return (
                <tr key={o.id || o.order_no || i} onClick={() => setActiveTab('orders')} title="انقر للانتقال إلى تفاصيل الأمر" className="h-9 hover:bg-rose-50/35 dark:hover:bg-slate-800/40 transition-colors cursor-pointer">
                  <td className="py-1.5 px-2.5 truncate"><span className="text-[10.5px] font-mono font-bold text-slate-800 dark:text-white py-0.5 px-2 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-full inline-block truncate max-w-full">{o.order_no}</span></td>
                  <td className="py-1.5 px-2.5 text-[11px] font-semibold text-slate-900 dark:text-white truncate" title={o.customer_name}>{o.customer_name}</td>
                  <td className="py-1.5 px-2.5 text-[11px] font-medium text-slate-600 dark:text-slate-300 truncate" title={o.product_name || o.item_name || 'بند تصنيع قياسي'}>{o.product_name || o.item_name || 'بند تصنيع قياسي'}</td>
                  <td className="py-1.5 px-2.5 text-[11px] font-mono font-semibold text-slate-600 dark:text-slate-300 truncate tabular-nums">{o.delivery_date ? String(o.delivery_date).split('T')[0] : '—'}</td>
                  <td className="py-1.5 px-2.5 truncate"><span className={`${stageBadge.color} border px-2 py-0.5 rounded-full text-[9.5px] font-bold inline-flex items-center truncate`}>{stageBadge.label}</span></td>
                </tr>
              );
            }) : (
              <tr><td colSpan="5" className="p-10 text-center text-slate-500 dark:text-slate-400 font-semibold text-xs">جميع أوامر التشغيل مجدولة ومكتملة بنجاح</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
export const LivePipeline = UpcomingDeliveriesCard;
export const UrgentDeliveriesTable = UpcomingDeliveriesCard;
export default UpcomingDeliveriesCard;
