import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/feedback/components/FeedbackOperationsViews.jsx
// جداول عمليات فحص الجودة الميدانية وعيوب التصنيع المتوافقة مع هوية النظام

const passBadge = 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/60';
const failBadge = 'bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-300 border-rose-200 dark:border-rose-800/60';
const warnBadge = 'bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800/60';

export function FeedbackOperationsViews({
  activeTab = 'inspections',
  inspections = [],
  defects = [],
  currencyDisplay,
  onOpenModal,
  onOpenCertModal
}) {
  const [subView, setSubView] = React.useState('inspections');
  const currCode = CurrencyService.getActiveCurrencyDef(currencyDisplay).code || '';

  const inspectionCols = [
    { key: 'code', header: 'كود الفحص والتاريخ', render: (insp) => (
      <div className="flex items-center gap-1.5">
        <span className="font-bold font-mono" style={{ color: 'var(--lp-ws-medallion-fg)' }}>#{insp.inspection_id || insp.id}</span>
        <span className="text-[10px] text-slate-500 dark:text-slate-400 font-mono">({String(insp.inspection_date || '').split('T')[0]})</span>
      </div>
    ) },
    { key: 'product', header: 'المنتج / الطلب', cellClassName: 'font-bold text-slate-900 dark:text-white', render: (insp) => insp.product_name || 'طلب عام' },
    { key: 'stage', header: 'مرحلة الإنتاج', cellClassName: 'text-slate-700 dark:text-slate-300', render: (insp) => insp.production_stage || '' },
    { key: 'checked', header: 'المفحوص', align: 'center', mono: true, tabular: true, cellClassName: 'text-slate-700 dark:text-slate-300', render: (insp) => insp.quantity_checked || 1 },
    { key: 'passed', header: 'الناجح', align: 'center', mono: true, tabular: true, cellClassName: 'font-bold', cellStyle: { color: 'var(--lp-ws-success)' }, render: (insp) => insp.quantity_passed || 1 },
    { key: 'failed', header: 'المعيب', align: 'center', mono: true, tabular: true, cellClassName: 'font-bold', cellStyle: { color: 'var(--lp-ws-danger)' }, render: (insp) => insp.quantity_failed || 0 },
    { key: 'result', header: 'النتيجة', align: 'center', render: (insp) => (
      <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${String(insp.inspection_result || '').toUpperCase() === 'PASS' ? passBadge : failBadge}`}>
        {insp.inspection_result || 'PASS'}
      </span>
    ) },
    { key: 'notes', header: 'الملاحظات', cellClassName: 'text-slate-500 dark:text-slate-400 max-w-xs truncate', render: (insp) => insp.notes || '' },
    { key: 'cert', header: 'شهادة الجودة', align: 'center', render: (insp) => (
      String(insp.inspection_result || '').toUpperCase() === 'PASS' && onOpenCertModal ? (
        <button
          type="button"
          onClick={() => onOpenCertModal(insp)}
          className="h-5 px-2 rounded text-[10px] font-bold border transition inline-flex items-center gap-1 cursor-pointer"
          style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }}
        >
          <span>كرت الفحص</span>
        </button>
      ) : <span className="text-slate-400"></span>
    ) },
  ];

  const defectCols = [
    { key: 'code', header: 'كود العيب والتاريخ', render: (def) => (
      <div className="flex items-center gap-1.5">
        <span className="font-bold font-mono" style={{ color: 'var(--lp-ws-danger)' }}>#{def.defect_id || def.id}</span>
        <span className="text-[10px] text-slate-500 dark:text-slate-400 font-mono">({String(def.defect_date || '').split('T')[0]})</span>
      </div>
    ) },
    { key: 'product', header: 'المنتج والمرحلة', cellClassName: 'font-bold text-slate-900 dark:text-white', render: (def) => `${def.product_name || 'فستان'}  ${def.production_stage || ''}` },
    { key: 'type', header: 'نوع العيب', cellClassName: 'text-slate-700 dark:text-slate-300', render: (def) => def.defect_type || '' },
    { key: 'severity', header: 'الدرجة', align: 'center', render: (def) => (
      <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${(def.severity || '') === 'Critical' ? failBadge : warnBadge}`}>
        {def.severity || 'Medium'}
      </span>
    ) },
    { key: 'cost', header: 'تكلفة الإصلاح', align: 'center', dir: 'ltr', mono: true, tabular: true, cellClassName: 'font-bold', cellStyle: { color: 'var(--lp-ws-danger)' }, render: (def) => `${(parseFloat(def.rework_cost || 0)).toLocaleString('en-US')} ${currCode}` },
    { key: 'cause', header: 'السبب المباشر', cellClassName: 'text-slate-500 dark:text-slate-400 max-w-xs truncate', render: (def) => def.root_cause || '' },
    { key: 'status', header: 'الحالة', align: 'center', render: (def) => (
      <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 text-[10px] font-bold">
        {def.status || 'Open'}
      </span>
    ) },
  ];

  const tabBtn = (active) => `h-6 px-2 rounded-md font-medium text-[10.5px] transition cursor-pointer flex items-center gap-1 ${
    active ? 'lp-brand-cta shadow-xs' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700'
  }`;

  const tableShellProps = {
    variant: 'dense',
    wrapperClassName: 'overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800 custom-scrollbar',
    tableClassName: 'table-auto',
    theadClassName: 'sticky top-0 z-10 bg-slate-50 dark:bg-slate-950 border-b border-slate-200 dark:border-slate-800',
    thClassName: 'h-7.5 py-1 px-2.5 text-[11px] font-bold text-slate-800 dark:text-slate-200 uppercase tracking-tight',
    tdClassName: 'py-1 px-2.5',
    emptyClassName: 'py-8 text-center bg-slate-50/50 dark:bg-slate-950/50',
  };

  return (
    <div className="space-y-1.5 select-none text-right" dir="rtl">
      <div className="h-8 px-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg flex items-center justify-between gap-2 shadow-xs">
        <div className="flex items-center gap-1">
          <button type="button" onClick={() => setSubView('inspections')} className={tabBtn(subView === 'inspections')}>
            <span>عمليات الفحص</span>
            <span className="text-[9.5px] bg-black/20 px-1 py-0.2 rounded font-mono tabular-nums">{inspections.length}</span>
          </button>
          <button type="button" onClick={() => setSubView('defects')} className={tabBtn(subView === 'defects')}>
            <span>سجل العيوب</span>
            <span className="text-[9.5px] bg-black/20 px-1 py-0.2 rounded font-mono tabular-nums">{defects.length}</span>
          </button>
        </div>

        <button
          type="button"
          onClick={() => onOpenModal(subView === 'inspections' ? 'inspection' : 'defect')}
          className="lp-brand-cta h-6 px-2.5 rounded-md font-medium text-[10.5px] transition flex items-center gap-1 cursor-pointer shadow-xs"
        >
          <svg className="w-2.5 h-2.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M12 4v16m8-8H4" />
          </svg>
          <span>{subView === 'inspections' ? 'فحص جودة جديد' : 'تسجيل عيب'}</span>
        </button>
      </div>

      {subView === 'inspections' && (
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-2.5 shadow-xs">
          <DataTable
            {...tableShellProps}
            columns={inspectionCols}
            rows={inspections}
            rowKey={(r, i) => r.inspection_id || r.id || i}
            emptyMessage={(
              <>
                <p className="text-xs font-bold text-slate-800 dark:text-slate-100">لا توجد عمليات فحص مسجلة حتى الآن</p>
                <span className="text-[10.5px] text-slate-500 dark:text-slate-400">ابدأ بتسجيل أول فحص باستخدام الزر أعلاه</span>
              </>
            )}
          />
        </div>
      )}

      {subView === 'defects' && (
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-2.5 shadow-xs">
          <DataTable
            {...tableShellProps}
            columns={defectCols}
            rows={defects}
            rowKey={(r, i) => r.defect_id || r.id || i}
            emptyMessage={<p className="text-xs font-bold text-slate-800 dark:text-slate-100">لا توجد عيوب تشغيلية مسجلة حالياً</p>}
          />
        </div>
      )}
    </div>
  );
}

export default FeedbackOperationsViews;
