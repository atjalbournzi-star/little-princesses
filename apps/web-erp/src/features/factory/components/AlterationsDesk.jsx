import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import { Header } from '../../../components/Header.jsx';

/**
 * AlterationsDesk - مكتب تذاكر تعديل البروفات ومتابعة الخياطين
 */
export function AlterationsDesk({
  alterationsList = [],
  loadingAlterations = false,
  fetchAlterations,
  handleUpdateAlterationStatus
}) {
  return (
    <div className="space-y-2.5 animate-fadeIn">
      {/* Header Card */}
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 p-4 shadow-xs flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="lp-mini-medallion w-10 h-10 rounded-full flex items-center justify-center text-lg font-bold shadow-2xs">
            ✂️
          </div>
          <div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white">مكتب تذاكر تعديل البروفات والمقاسات (Alterations Desk)</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">متابعة الفساتين العائدة لتعديل المقاسات، تصنيف الأسباب، وإعادة توجيهها للخياطين</p>
          </div>
        </div>

        <button
          type="button"
          onClick={fetchAlterations}
          disabled={loadingAlterations}
          className="lp-crm-btn-secondary no-lift h-8 px-3.5 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold transition flex items-center gap-1.5 cursor-pointer"
        >
          <span>{loadingAlterations ? 'جاري التحديث...' : '🔄 تحديث التذاكر'}</span>
        </button>
      </div>

      {/* Alterations Table / List */}
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 p-4 shadow-xs space-y-3">
        <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <span className="font-bold text-sm text-slate-900 dark:text-white">قائمة تذاكر التعديل الحالية</span>
            <span className="lp-crm-kpi-chip text-xs bg-rose-50 dark:bg-pink-950/60 text-rose-700 dark:text-pink-300 border border-rose-200 dark:border-pink-800/60 font-bold px-2.5 py-0.5 rounded-full font-mono">
              {alterationsList.length} تذكرة
            </span>
          </div>
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {alterationsList.filter(a => a.status !== 'completed').length} قيد التشغيل 🪡
          </span>
        </div>

        {alterationsList.length === 0 ? (
          <div className="py-16 text-center text-slate-500 dark:text-slate-400 space-y-2">
            <span className="text-4xl block">✨</span>
            <p className="text-sm font-bold">لا توجد تذاكر تعديل مسجلة حالياً</p>
            <p className="text-xs text-teal-700 dark:text-teal-400">جميع البروفات ومقاسات الفساتين دقيقة ومطابقة تماماً 👑</p>
          </div>
        ) : (
          <DataTable
            variant="comfortable"
            wrapperClassName="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800"
            tableClassName="w-full text-xs"
            theadRowClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-bold border-b border-slate-200 dark:border-slate-800"
            thClassName="p-3 text-right"
            tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]"
            rowClassName="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition"
            tdClassName="p-3"
            rows={alterationsList}
            rowKey="id"
            columns={[
              { key: 'order', header: 'رقم الطلب', mono: true, cellClassName: 'font-bold text-fuchsia-700 dark:text-pink-300', render: (alt) => alt.order_no || ('ORD-' + alt.order_id) },
              { key: 'customer', header: 'العميل / الأميرة', cellClassName: 'font-bold text-slate-900 dark:text-white', render: (alt) => alt.customer_name || 'عميل' },
              { key: 'dress', header: 'الموديل', cellClassName: 'text-slate-900 dark:text-white', render: (alt) => alt.dress_type || 'فستان' },
              { key: 'reason', header: 'سبب التعديل', cellClassName: 'font-semibold text-fuchsia-800 dark:text-pink-200', render: (alt) => alt.alteration_reason },
              { key: 'notes', header: 'ملاحظات التعديل الدقيقة', cellClassName: 'text-slate-500 dark:text-slate-400 max-w-xs truncate', cellTitle: (alt) => alt.adjustment_notes, render: (alt) => alt.adjustment_notes },
              { key: 'severity', header: 'الأهمية', render: (alt) => <span className={`px-2 py-0.5 rounded-full text-[10.5px] font-bold ${alt.severity === 'urgent' ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/60' : 'bg-fuchsia-50 dark:bg-fuchsia-950/50 text-fuchsia-700 dark:text-fuchsia-300 border border-fuchsia-200 dark:border-fuchsia-800/60'}`}>{alt.severity === 'urgent' ? 'عاجل ⚡' : 'عادي'}</span> },
              { key: 'tailor', header: 'الخياط المسند', cellClassName: 'font-medium text-slate-900 dark:text-white', render: (alt) => alt.assigned_tailor || 'غير مسند' },
              { key: 'target_date', header: 'موعد الإنجاز', mono: true, cellClassName: 'text-slate-500 dark:text-slate-400', render: (alt) => alt.target_date || '—' },
              { key: 'status', header: 'الحالة', render: (alt) => <span className={`px-2 py-0.5 rounded-full text-[10.5px] font-bold ${alt.status === 'completed' ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60' : (alt.status === 'in_progress' ? 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800/60' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700')}`}>{alt.status === 'completed' ? 'تم الإنجاز ✅' : (alt.status === 'in_progress' ? 'قيد الخياطة 🪡' : 'معلق ⏳')}</span> },
              { key: 'actions', header: 'الإجراء', align: 'center', render: (alt) => (alt.status !== 'completed' ? (<div className="flex items-center justify-center gap-1.5">{alt.status !== 'in_progress' && <button type="button" onClick={() => handleUpdateAlterationStatus(alt.id, 'in_progress')} className="px-2 py-1 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-[10.5px] font-bold shadow-2xs cursor-pointer" title="بدء الخياطة والتعديل">بدء 🪡</button>}<button type="button" onClick={() => handleUpdateAlterationStatus(alt.id, 'completed')} className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-[10.5px] font-bold shadow-2xs cursor-pointer" title="اعتماد إتمام التعديل">إنجاز ✅</button></div>) : <span className="text-emerald-600 dark:text-emerald-400 font-bold text-xs">جاهز للاستلام 👑</span>) },
            ]}
          />
        )}
      </div>
    </div>
  );
}

export default AlterationsDesk;
