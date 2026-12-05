import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState } from 'react';

const getPieceQaStatus = (row) => String((row && row.order_stages && row.order_stages.qa_status) || (row && row.qa_status) || '').trim().toLowerCase();
const isPieceQaApproved = (row) => ['approved', 'passed'].includes(getPieceQaStatus(row));
const isPieceQaRejected = (row) => ['rejected', 'failed', 'fail', 'rework'].includes(getPieceQaStatus(row));
const isPiecePaid = (row) => Boolean(row && (row.payment_status === 'paid' || row.paid_at || row.status === 'Paid'));
const getPieceTotalAmount = (row) => (parseFloat((row && (row.piece_rate_amount != null ? row.piece_rate_amount : row.wage_amount)) || 0) || 0) * (parseInt((row && row.pieces_count) || 1, 10) || 1);

export function PieceRateDetailsModal({
  selectedTailorForPieces, onClose, loadingPieces, tailorPieces = [],
  piecesError = null, currencyDisplay = 'YER', onLiquidatePieces, showToast
}) {
  const [submitting, setSubmitting] = useState(false);
  if (!selectedTailorForPieces) return null;

  const workerName = selectedTailorForPieces.employee_name || selectedTailorForPieces.name || 'الفني';
  const workerId = selectedTailorForPieces.employee_id || selectedTailorForPieces.id;
  const items = tailorPieces || [];
  const approvedItems = items.filter((p) => isPieceQaApproved(p) && !isPiecePaid(p));
  const reworkItems = items.filter((p) => !isPieceQaApproved(p));
  const eligibleTotal = approvedItems.reduce((sum, p) => sum + getPieceTotalAmount(p), 0);

  const handleDisburse = async () => {
    if (eligibleTotal <= 0 || approvedItems.length === 0) return;
    if (!confirm(`اعتماد وصرف ${approvedItems.length} قطعة مستحقة بمبلغ ${eligibleTotal.toLocaleString('en-US')} ${currencyDisplay}؟`)) return;
    setSubmitting(true);
    try {
      if (onLiquidatePieces) {
        await onLiquidatePieces(workerId, approvedItems.map((p) => p.id));
      } else {
        const res = await apiFetch('/api/hr/liquidate-pieces', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ worker_id: workerId, item_ids: approvedItems.map((p) => p.id) })
        }).then((r) => r.json());
        if (res.success) { onClose && onClose(); showToast && showToast(res.message || 'تم اعتماد وصرف الأجور بنجاح', 'success'); }
        else alert(res.message || 'تعذر اعتماد وصرف القطع');
      }
    } catch (e) { alert('حدث خطأ أثناء الصرف: ' + e.message); }
    finally { setSubmitting(false); }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs overflow-hidden animate-fadeIn" dir="rtl">
      <div className="lp-crm-portal-card w-full max-w-3xl max-h-[85vh] flex flex-col justify-between bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700 rounded-[24px] shadow-2xl overflow-hidden">
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" /></svg>
            </span>
            <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">كشف القطع التفصيلي — {workerName}</h3>
          </div>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs cursor-pointer">✕</button>
        </div>

        <div className="px-5 py-3 bg-slate-50/70 dark:bg-[#0B132B]/80 border-b border-slate-200 dark:border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-xs shrink-0">
          <div className="lp-crm-section-box bg-white dark:bg-slate-800/40 p-2 rounded-xl border border-slate-200 dark:border-slate-700/50">
            <span className="text-[10px] text-slate-500 dark:text-slate-400 block">إجمالي القطع</span>
            <span className="font-extrabold font-mono text-slate-900 dark:text-white">{items.length} قطعة</span>
          </div>
          <div className="bg-emerald-50 dark:bg-emerald-950/30 p-2 rounded-xl border border-emerald-200 dark:border-emerald-800/40">
            <span className="text-[10px] text-emerald-700 dark:text-emerald-400 block">مطابق للجودة</span>
            <span className="font-extrabold font-mono text-emerald-700 dark:text-emerald-300">{approvedItems.length} قطعة</span>
          </div>
          <div className="bg-rose-50 dark:bg-rose-950/30 p-2 rounded-xl border border-rose-200 dark:border-rose-800/40">
            <span className="text-[10px] text-rose-700 dark:text-rose-400 block">مستبعد / تعديل</span>
            <span className="font-extrabold font-mono text-rose-700 dark:text-rose-300">{reworkItems.length} قطعة</span>
          </div>
          <div className="bg-amber-50 dark:bg-amber-950/30 p-2 rounded-xl border border-amber-200 dark:border-amber-800/40">
            <span className="text-[10px] text-amber-700 dark:text-amber-400 block">المستحق المعتمد</span>
            <span dir="ltr" className="font-extrabold font-mono text-amber-800 dark:text-amber-300">{eligibleTotal.toLocaleString('en-US')} {currencyDisplay}</span>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto custom-scrollbar p-4 min-h-0">
          {loadingPieces ? (
            <div className="p-12 text-center text-slate-500 text-xs font-semibold">جاري فحص كشف الجودة والقطع...</div>
          ) : piecesError ? (
            <div className="p-8 text-center text-rose-600 dark:text-rose-300 text-xs font-bold">تعذر جلب كشف القطع من أوامر التشغيل ({piecesError})</div>
          ) : items.length === 0 ? (
            <div className="p-8 text-center text-slate-500 text-xs font-semibold">لا توجد قطع معلقة غير مصفّاة لهذا الفني</div>
          ) : (
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 dark:border-slate-700/60">
              <table className="w-full text-right text-xs border-collapse">
                <thead className="bg-slate-50 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="p-2.5">أمر التشغيل</th>
                    <th className="p-2.5">الموديل والتفصيل</th>
                    <th className="p-2.5">المرحلة</th>
                    <th className="p-2.5 text-center">تاريخ الإنجاز</th>
                    <th className="p-2.5 text-center">حالة الجودة</th>
                    <th className="p-2.5">سعر القطعة</th>
                    <th className="p-2.5 text-center">الاستحقاق</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60 bg-white dark:bg-[#111C38] text-slate-800 dark:text-slate-200">
                  {items.map((p) => {
                    const po = p.production_orders || {};
                    const isApproved = isPieceQaApproved(p), isRejected = !isApproved && isPieceQaRejected(p), isPaid = isPiecePaid(p), amt = getPieceTotalAmount(p);
                    return (
                      <tr key={p.id} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors">
                        <td className="p-2.5 font-mono font-bold" style={{ color: 'var(--lp-ws-medallion-fg)' }}>{po.order_number || p.production_order_no || p.order_no || p.production_order_id || '—'}</td>
                        <td className="p-2.5 font-bold text-slate-900 dark:text-white text-[11px]">{po.product_name || p.product_name || p.child_name || 'تفصيل مخصص'}</td>
                        <td className="p-2.5"><span className="lp-crm-kpi-chip px-2 py-0.5 rounded-full text-[10px] border border-slate-200 dark:border-slate-700">{p.stage_name || p.stage || 'خياطة'}</span></td>
                        <td className="p-2.5 text-center font-mono text-slate-500 text-[11px]">{(p.completed_at || '').slice(0, 10) || '—'}</td>
                        <td className="p-2.5 text-center">
                          {isApproved ? <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-500/20 dark:text-emerald-300 dark:border-emerald-500/40">معتمد</span>
                            : isRejected ? <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-500/20 dark:text-rose-300 dark:border-rose-500/40">مرفوض / تعديل</span>
                            : <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-500/20 dark:text-amber-300 dark:border-amber-500/40">بانتظار الفحص</span>}
                        </td>
                        <td className="p-2.5 font-mono text-xs" dir="ltr">
                          {isApproved ? <span className="font-bold text-emerald-700 dark:text-amber-300">{amt.toLocaleString('en-US')} {currencyDisplay}</span>
                            : <span className={isRejected ? 'line-through text-slate-400' : 'text-slate-500'}>{amt.toLocaleString('en-US')}</span>}
                        </td>
                        <td className="p-2.5 text-center text-[10px] font-bold">
                          {isPaid ? <span className="text-emerald-600 dark:text-emerald-400">مصفى بسند</span>
                            : isApproved ? <span className="text-amber-600 dark:text-amber-400">جاهز للصرف</span>
                            : isRejected ? <span className="text-slate-400">موقوف للجودة</span>
                            : <span className="text-amber-600/80 dark:text-amber-300/80">معلق للاعتماد</span>}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2 shrink-0">
          <div className="text-xs">
            <span className="text-slate-500 dark:text-slate-400 font-semibold">المؤهل للصرف: </span>
            <span dir="ltr" className="font-mono font-extrabold text-emerald-700 dark:text-emerald-400 text-sm">{eligibleTotal.toLocaleString('en-US')} {currencyDisplay}</span>
            <span className="text-[10.5px] text-slate-500 mr-2">({approvedItems.length} من {items.length} قطعة)</span>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold cursor-pointer">إغلاق</button>
            <button type="button" disabled={submitting || eligibleTotal <= 0} onClick={handleDisburse} className={`h-9 px-5 rounded-full text-xs font-bold transition ${submitting || eligibleTotal <= 0 ? 'bg-slate-200 dark:bg-slate-800 text-slate-400 cursor-not-allowed opacity-60' : 'lp-brand-cta no-lift cursor-pointer'}`}>
              {submitting ? 'جاري الصرف والتسوية...' : `اعتماد وصرف (${eligibleTotal.toLocaleString('en-US')} ${currencyDisplay})`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
export const PiecesModal = PieceRateDetailsModal;
export default PieceRateDetailsModal;
