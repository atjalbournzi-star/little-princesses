import React from 'react';

export function CommissionsView({
  commissions = [], tailorSummaries = [],
  loadCommissions, loadTailorSummaries,
  onOpenPiecesModal, onOpenPayoutModal, currencyDisplay = 'YER',
}) {
  return (
    <div className="lp-crm-portal-card h-full min-h-0 flex flex-col bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden animate-fadeIn select-none">
      <div className="lp-crm-portal-header flex items-center justify-between gap-3 px-4 py-3 border-b border-slate-200 dark:border-slate-800 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 13.255A23.931 23.931 0 0112 15c-3.183 0-6.22-.62-9-1.745M16 6V4a2 2 0 00-2-2h-4a2 2 0 00-2 2v2m4 6h.01M5 20h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
          </span>
          <div className="min-w-0">
            <h3 className="text-xs font-extrabold text-slate-900 dark:text-white truncate">محفظة أجور القطع التراكمية للخياطين</h3>
            <p className="text-[10.5px] text-slate-500 dark:text-slate-400 truncate">القطع المعتمدة من المعمل الجاهزة للصرف بسند رسمي وتصفية فورية من الخزينة</p>
          </div>
        </div>
        <button type="button" onClick={() => { loadTailorSummaries(); loadCommissions && loadCommissions(); }} className="lp-crm-btn-secondary no-lift h-8 px-3 rounded-full bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 text-[11px] font-bold border border-slate-200 dark:border-slate-700 cursor-pointer shrink-0">
          تحديث المحفظة
        </button>
      </div>

      {tailorSummaries.length === 0 ? (
        <div className="p-10 text-center text-slate-500 dark:text-slate-400 my-auto">
          <p className="text-xs font-extrabold text-slate-800 dark:text-white">لا توجد أجور قطع معلقة بانتظار الصرف حالياً</p>
          <p className="text-[11px] mt-1">عندما يعتمد المشرف جودة الفساتين ستتجمع القطع هنا تلقائياً لكل خياط.</p>
        </div>
      ) : (
        <div className="flex-1 min-h-0 overflow-auto custom-scrollbar">
          <table className="w-full text-right text-xs border-collapse">
            <thead className="sticky top-0 z-10 bg-slate-50/90 dark:bg-slate-900/95 text-slate-700 dark:text-white font-bold border-b border-slate-200 dark:border-slate-800">
              <tr className="h-9">
                <th className="py-2 px-3 text-[11px]">الفني / الخياط</th>
                <th className="py-2 px-2 text-[11px] text-center">القطع المعلقة</th>
                <th className="py-2 px-3 text-[11px]">المستحق المعلق</th>
                <th className="py-2 px-2 text-[11px] text-center">متوسط الجودة</th>
                <th className="py-2 px-2 text-[11px] text-center">نسبة الالتزام</th>
                <th className="py-2 px-2 text-[11px] text-center">المصروف سابقاً</th>
                <th className="py-2 px-2 text-[11px] text-center">إجراءات المحاسب</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38] font-medium">
              {tailorSummaries.map((t, idx) => (
                <tr key={idx} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                  <td className="py-2 px-3">
                    <span className="font-bold text-slate-900 dark:text-white block">{t.employee_name}</span>
                    <span className="lp-crm-kpi-chip text-[10px] font-bold bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800/40 px-2 py-0.2 rounded-full border inline-block mt-0.5">{t.role || 'خياط'}</span>
                  </td>
                  <td className="py-2 px-2 text-center">
                    <button type="button" onClick={() => onOpenPiecesModal(t)} className={`font-mono font-bold px-2.5 py-0.5 rounded-full text-[11px] cursor-pointer border ${t.unpaid_pieces_count > 0 ? 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800/40' : 'bg-slate-100 text-slate-500 border-slate-200 dark:bg-slate-800 dark:text-slate-400'}`}>
                      {t.unpaid_pieces_count} قطعة
                    </button>
                  </td>
                  <td className="py-2 px-3">
                    <span dir="ltr" className="font-extrabold font-mono tabular-nums block" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{t.unpaid_total_amount.toLocaleString('en-US')} <span className="text-[10px] text-slate-400 font-sans">{currencyDisplay}</span></span>
                    {t.unpaid_tasks_count > 0 && <span className="text-[10px] text-slate-400">({t.unpaid_tasks_count} أمر تشغيل)</span>}
                  </td>
                  <td className="py-2 px-2 text-center font-bold">{t.avg_quality ? <span className="text-amber-600 dark:text-amber-400"> {t.avg_quality}</span> : <span className="text-slate-400">—</span>}</td>
                  <td className="py-2 px-2 text-center">
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${t.on_time_rate >= 80 ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/40' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800/40'}`}>{t.on_time_rate}%</span>
                  </td>
                  <td className="py-2 px-2 text-center text-slate-500 dark:text-slate-400 font-mono text-[11px]">{t.paid_pieces_count > 0 ? `${t.paid_pieces_count} قطعة (${t.paid_total_amount.toLocaleString('en-US')} ${currencyDisplay})` : '—'}</td>
                  <td className="py-2 px-2 text-center">
                    <div className="flex items-center justify-center gap-1.5">
                      <button type="button" onClick={() => onOpenPiecesModal(t)} className="lp-crm-btn-secondary no-lift h-7 px-2.5 text-[10.5px] font-bold rounded-full bg-white dark:bg-slate-800 text-slate-700 dark:text-white border border-slate-200 dark:border-slate-700 cursor-pointer">كشف القطع</button>
                      {t.unpaid_pieces_count > 0 && t.unpaid_total_amount > 0 ? (
                        <button type="button" onClick={() => onOpenPayoutModal(t)} className="lp-brand-cta no-lift h-7 px-3 text-[10.5px] font-bold rounded-full shadow-xs cursor-pointer">صرف المستحقات</button>
                      ) : t.unpaid_pieces_count > 0 ? (
                        <span className="text-[10px] text-amber-700 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800/40 px-2 py-0.5 rounded-full font-bold">بانتظار الفحص</span>
                      ) : (
                        <span className="text-[10px] text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800/40 px-2 py-0.5 rounded-full font-bold">مصفى بالكامل</span>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
export const TailorCommissionTable = CommissionsView;
export default CommissionsView;
