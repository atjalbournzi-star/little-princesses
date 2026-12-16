import React, { useState } from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import { Header } from '../../../components/Header.jsx';
import { getLocalTodayIso } from '../../../config/constants.js';
import { FittingSlaBadge } from '../../../components/ui/FittingSlaBadge.jsx';

// src/features/orders/components/OrderAlterationModal.jsx
export function OrderAlterationModal({
  order,
  onClose,
  onSaveAlteration,
  submittingAlteration
}) {
  if (!order) return null;
  const todayStr = getLocalTodayIso();

  const [alterationForm, setAlterationForm] = useState({
    reason: 'مقاس غير مضبوط (ضيق/واسع)',
    notes: '',
    severity: 'normal',
    target_date: order.delivery_date ? String(order.delivery_date).split('T')[0] : todayStr,
    assigned_tailor: ''
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    onSaveAlteration({
      payload: {
        order_id: order.id,
        order_no: order.order_no || `ORD-${order.id}`,
        customer_name: order.customer_name || 'عميل',
        dress_type: order.product_name || 'فستان',
        alteration_reason: alterationForm.reason,
        adjustment_notes: alterationForm.notes,
        severity: alterationForm.severity,
        target_date: alterationForm.target_date,
        assigned_tailor: alterationForm.assigned_tailor
      },
      onSuccess: onClose
    });
  };

  const inputCls = "w-full h-9 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-slate-100 text-xs font-medium outline-none focus:border-fuchsia-600";
  const labelCls = "block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1";

  return (
    <AppModal isOpen onClose={onClose} variant="portal" size="lg" hideHeader backdropClassName="bg-black/60 animate-fadeIn" panelClassName="dark:border-slate-700">
        {/* Header */}
        <div className="lp-crm-portal-header flex items-center justify-between px-5 py-3.5 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="lp-mini-medallion w-9 h-9 rounded-full flex items-center justify-center text-base shadow-xs">
              ✂️
            </div>
            <div>
              <h3 className="text-sm font-black text-slate-900 dark:text-slate-100">تذكرة تعديل بروفة ومقاس (Fitting Alteration Ticket)</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                طلب: {order.order_no || order.id} • {order.customer_name}
              </p>
            </div>
          </div>
          <button onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center font-bold text-xs cursor-pointer">✕</button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-3">
          {/* Dress preview */}
          <div className="lp-crm-section-box p-3 bg-rose-50/60 dark:bg-pink-950/30 rounded-2xl border border-rose-200 dark:border-pink-800/50 flex items-center justify-between text-xs">
            <div className="space-y-0.5">
              <span className="font-bold text-slate-900 dark:text-slate-100">{order.product_name || 'فستان'}</span>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">للأميرة: {order.child_name || 'الأميرة'}</span>
            </div>
            <div className="flex items-center gap-1.5">
              <FittingSlaBadge deliveryDate={alterationForm.target_date || order.delivery_date} status={order.status} />
              <span className="font-mono text-purple-700 dark:text-purple-300 font-bold bg-white dark:bg-slate-800 px-2 py-0.5 rounded-md border border-purple-200 dark:border-purple-800">
                {order.order_no || order.id}
              </span>
            </div>
          </div>

          {/* Reason */}
          <div>
            <label className={labelCls}>سبب ووجه التعديل المطلوب <span className="text-rose-600 font-bold">*</span></label>
            <select value={alterationForm.reason} onChange={e => setAlterationForm({ ...alterationForm, reason: e.target.value })} className={inputCls}>
              <option value="مقاس غير مضبوط (ضيق/واسع)">مقاس غير مضبوط (ضيق / واسع)</option>
              <option value="طول الفستان (طويل/قصير)">طول الفستان (طويل / قصير)</option>
              <option value="تعديل خصر/صدر">تعديل الخصر أو الصدر</option>
              <option value="تعديل سحاب/أزرار">تعديل سحاب / أزرار / مشابك</option>
              <option value="رغبة العميل/تغيير تفاصيل">رغبة العميل / إضافة أو إزالة تفاصيل</option>
              <option value="عيب خياطة/جودة">ملاحظة فحص جودة / عيب تشطيب</option>
            </select>
          </div>

          {/* Notes */}
          <div>
            <label className={labelCls}>ملاحظات التعديل الدقيقة للورشة والخياط <span className="text-rose-600 font-bold">*</span></label>
            <div className="flex flex-wrap gap-1 mb-1.5">
              {['تقصير الطول 2 سم', 'تضييق الخصر 1.5 سم', 'توسيع الصدر 2 سم', 'ضبط السحاب والبطانة'].map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setAlterationForm((p) => ({ ...p, notes: p.notes ? `${p.notes}  ${preset}` : preset }))}
                  className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-fuchsia-50 dark:bg-fuchsia-950/40 text-fuchsia-800 dark:text-fuchsia-200 border border-fuchsia-200 dark:border-fuchsia-800 hover:bg-fuchsia-100 cursor-pointer"
                >
                  + {preset}
                </button>
              ))}
            </div>
            <textarea
              required
              rows="3"
              value={alterationForm.notes}
              onChange={e => setAlterationForm({ ...alterationForm, notes: e.target.value })}
              className="w-full p-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs text-slate-900 dark:text-slate-100 outline-none focus:border-purple-600 resize-none"
            ></textarea>
          </div>

          {/* Severity & Target Date */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={labelCls}>درجة الأهمية والسرعة</label>
              <select value={alterationForm.severity} onChange={e => setAlterationForm({ ...alterationForm, severity: e.target.value })} className={inputCls}>
                <option value="normal">عادي (جدول المشغل القياسي)</option>
                <option value="urgent">عاجل جداً ⚡ (بروفة سريعة)</option>
              </select>
            </div>
            <div>
              <label className={labelCls}>موعد التسليم بعد التعديل</label>
              <input type="date" value={alterationForm.target_date} onChange={e => setAlterationForm({ ...alterationForm, target_date: e.target.value })} className={inputCls} />
            </div>
          </div>

          {/* Assigned Tailor */}
          <div>
            <label className={labelCls}>إسناد إلى خياط / فني معين (اختياري)</label>
            <input type="text" value={alterationForm.assigned_tailor} onChange={e => setAlterationForm({ ...alterationForm, assigned_tailor: e.target.value })} className={inputCls} />
          </div>

          {/* Submit */}
          <div className="pt-2 flex items-center gap-2">
            <button type="submit" disabled={submittingAlteration} className="lp-brand-cta no-lift flex-1 h-9 px-4 rounded-full font-bold text-xs shadow-xs transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50">
              <span>{submittingAlteration ? 'جاري الحفظ...' : '✂️ قيد التذكرة وإرسالها للمشغل'}</span>
            </button>
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs transition cursor-pointer">
              إلغاء
            </button>
          </div>
        </form>
    </AppModal>
  );
}

export default OrderAlterationModal;
