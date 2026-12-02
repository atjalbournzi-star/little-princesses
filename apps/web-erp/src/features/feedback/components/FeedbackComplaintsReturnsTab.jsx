import React from 'react';

// src/features/feedback/components/FeedbackComplaintsReturnsTab.jsx
// جداول شكاوى العملاء والمقاسات وسجل مرتجعات الفساتين

export function FeedbackComplaintsReturnsTab({
  activeTab,
  complaints = [],
  returns = [],
  currencyDisplay,
  onOpenModal,
  onUpdateComplaintStatus,
  onUpdateReturnStatus
}) {
  return (
    <div className="space-y-6">
      {/* 1. تبويب سجل الشكاوى والمقاسات */}
      {activeTab === 'complaints' && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-slate-200 dark:border-slate-800">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-bold text-sm text-slate-900 dark:text-slate-100">سجل شكاوى العملاء والمقاسات (Customer Complaints)</h3>
                <span className="text-[11px] bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-300 font-bold px-2 py-0.5 rounded-full border border-rose-200 dark:border-rose-800/60 tabular-nums">
                  {complaints.filter(c => (c.status||'') !== 'Closed').length} شكوى مفتوحة
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">متابعة دقيقة لشكاوى المقاسات والتشطيب والتسليم وحالات الإغلاق والتعويض المالي</p>
            </div>
            <button
              onClick={() => onOpenModal('complaint')}
              className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-xl text-xs font-bold cursor-pointer flex items-center gap-1.5 self-start sm:self-auto transition"
            >
              <span>➕ تسجيل شكوى جديدة</span>
            </button>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
            <table className="w-full text-right text-xs">
              <thead>
                <tr className="bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-300 font-semibold border-b border-slate-200 dark:border-slate-800">
                  <th className="p-3">رقم الشكوى والتاريخ</th>
                  <th className="p-3">اسم العميل والطلب</th>
                  <th className="p-3">نوع الشكوى</th>
                  <th className="p-3 text-center">الخطورة</th>
                  <th className="p-3">التفاصيل</th>
                  <th className="p-3 text-center">التعويض (COPQ)</th>
                  <th className="p-3 text-center">الحالة الحالية</th>
                  <th className="p-3 text-center">الإجراء السريع</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800 bg-white dark:bg-slate-900">
                {complaints.length === 0 ? (
                  <tr><td colSpan="8" className="p-10 text-center text-slate-500 dark:text-slate-400">لا توجد شكاوى مسجلة حتى الآن 🟢</td></tr>
                ) : (
                  complaints.map((c, idx) => (
                    <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors">
                      <td className="p-3">
                        <div className="font-bold font-mono tabular-nums text-rose-600 dark:text-rose-400">#{c.id || c.complaint_id || `CMP-${idx+1}`}</div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono tabular-nums">{String(c.complaint_date || c.created_at || '').split('T')[0]}</div>
                      </td>
                      <td className="p-3">
                        <div className="font-bold text-slate-900 dark:text-slate-100">{c.customer_name || 'عميل راقٍ'}</div>
                        {c.order_id && <div className="text-[11px] font-mono tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>طلب #{c.order_id}</div>}
                      </td>
                      <td className="p-3 font-semibold text-slate-900 dark:text-slate-100">
                        {c.complaint_type === 'sizing' ? 'مقاسات وتعديل 👗' : c.complaint_type === 'finishing' ? 'تشطيب وخياطة ✂️' : c.complaint_type === 'delivery' ? 'تأخير تسليم ⏱️' : (c.complaint_type || 'عام')}
                      </td>
                      <td className="p-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          (c.severity === 'critical' || c.severity === 'Critical') ? 'bg-rose-100 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' :
                          (c.severity === 'high' || c.severity === 'High') ? 'bg-amber-100 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                        }`}>
                          {c.severity || 'Medium'}
                        </span>
                      </td>
                      <td className="p-3 text-slate-500 dark:text-slate-400 max-w-xs truncate">{c.description || '--'}</td>
                      <td className="p-3 text-center font-mono tabular-nums font-bold text-rose-600 dark:text-rose-400">
                        {(parseFloat(c.compensation_cost || 0)).toLocaleString('en-US')} {currencyDisplay}
                      </td>
                      <td className="p-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-[10.5px] font-bold ${
                          c.status === 'Closed' ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60' :
                          c.status === 'resolved' ? 'bg-sky-50 dark:bg-sky-950/40 text-sky-700 dark:text-sky-300 border border-sky-200 dark:border-sky-800/60' :
                          'bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800/60'
                        }`}>
                          {c.status === 'Closed' ? 'مغلقة 🔒' : c.status === 'resolved' ? 'تم الحل 🟢' : 'قيد التحقيق 🟡'}
                        </span>
                      </td>
                      <td className="p-3 text-center">
                        <div className="flex items-center justify-center gap-1">
                          {c.status !== 'resolved' && c.status !== 'Closed' && (
                            <button
                              onClick={() => onUpdateComplaintStatus(c, 'resolved')}
                              className="px-2 py-1 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 rounded text-[10px] font-bold transition cursor-pointer"
                            >
                              حل ✅
                            </button>
                          )}
                          {c.status !== 'Closed' && (
                            <button
                              onClick={() => onUpdateComplaintStatus(c, 'Closed')}
                              className="px-2 py-1 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 rounded text-[10px] font-bold transition cursor-pointer"
                            >
                              إغلاق 🔒
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 2. تبويب سجل المرتجعات و COPQ */}
      {activeTab === 'returns' && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-3 border-b border-slate-200 dark:border-slate-800">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-bold text-sm text-slate-900 dark:text-slate-100">سجل مرتجعات الفساتين وتكاليف الاسترجاع (Returns & COPQ)</h3>
                <span
                  className="text-[11px] font-bold px-2 py-0.5 rounded-full border tabular-nums"
                  style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }}
                >
                  {returns.length} مرتجع مسجل
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">توثيق أسباب الإرجاع، حالة الفستان (قابل للإصلاح / هالك)، ومبالغ الاسترداد والاستبدال</p>
            </div>
            <button
              onClick={() => onOpenModal('return')}
              className="lp-brand-cta px-4 py-2 rounded-xl text-xs font-bold cursor-pointer flex items-center gap-1.5 self-start sm:self-auto transition"
            >
              <span>➕ تسجيل مرتجع فستان</span>
            </button>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
            <table className="w-full text-right text-xs">
              <thead>
                <tr className="bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-300 font-semibold border-b border-slate-200 dark:border-slate-800">
                  <th className="p-3">رقم المرتجع والتاريخ</th>
                  <th className="p-3">العميل والطلب</th>
                  <th className="p-3">سبب الإرجاع</th>
                  <th className="p-3 text-center">حالة الفستان</th>
                  <th className="p-3">الإجراء المتخذ</th>
                  <th className="p-3 text-center">مبلغ الاسترداد</th>
                  <th className="p-3 text-center">تكلفة الاستبدال</th>
                  <th className="p-3 text-center">الحالة</th>
                  <th className="p-3 text-center">إجراء</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800 bg-white dark:bg-slate-900">
                {returns.length === 0 ? (
                  <tr><td colSpan="9" className="p-10 text-center text-slate-500 dark:text-slate-400">لا توجد مرتجعات مسجلة حتى الآن 👗✨</td></tr>
                ) : (
                  returns.map((ret, idx) => (
                    <tr key={idx} className="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors">
                      <td className="p-3">
                        <div className="font-bold font-mono tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>#{ret.id || ret.return_id || `RET-${idx+1}`}</div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400 font-mono tabular-nums">{String(ret.return_date || ret.created_at || '').split('T')[0]}</div>
                      </td>
                      <td className="p-3">
                        <div className="font-bold text-slate-900 dark:text-slate-100">{ret.customer_name || 'عميل'}</div>
                        {ret.order_id && <div className="text-[11px] font-mono tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>طلب #{ret.order_id}</div>}
                      </td>
                      <td className="p-3 font-semibold text-slate-900 dark:text-slate-100">{ret.return_reason || 'عيب جودة'}</td>
                      <td className="p-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          ret.condition === 'damaged' ? 'bg-rose-100 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' : 'bg-emerald-100 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300'
                        }`}>
                          {ret.condition === 'damaged' ? 'هالك / تالف ❌' : 'قابل للإصلاح ✂️'}
                        </span>
                      </td>
                      <td className="p-3 text-slate-500 dark:text-slate-400 max-w-xs truncate">{ret.action_taken || '--'}</td>
                      <td className="p-3 text-center font-mono tabular-nums font-bold text-rose-600 dark:text-rose-400">
                        {(parseFloat(ret.refund_amount || 0)).toLocaleString('en-US')} {currencyDisplay}
                      </td>
                      <td className="p-3 text-center font-mono tabular-nums font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
                        {(parseFloat(ret.replacement_cost || 0)).toLocaleString('en-US')} {currencyDisplay}
                      </td>
                      <td className="p-3 text-center">
                        <span className="px-2 py-0.5 rounded bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[10.5px] font-bold">
                          {ret.status || 'Processing'}
                        </span>
                      </td>
                      <td className="p-3 text-center">
                        {ret.status !== 'Completed' && (
                          <button
                            onClick={() => onUpdateReturnStatus(ret, 'Completed')}
                            className="px-2 py-1 bg-emerald-50 hover:bg-emerald-100 text-emerald-700 rounded text-[10px] font-bold transition cursor-pointer"
                          >
                            اكتمال ✅
                          </button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default FeedbackComplaintsReturnsTab;
