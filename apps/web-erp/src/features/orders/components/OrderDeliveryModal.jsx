import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState } from 'react';
import { BrandService } from '../../../services/brandService.js';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/orders/components/OrderDeliveryModal.jsx
export function OrderDeliveryModal({
  order,
  onClose,
  customers = [],
  currencyDisplay = CurrencyService.getActiveCurrencyDef().display,
  onConfirmDelivery,
  submittingDelivery,
  accounts = []
}) {
  const tot = parseFloat(order?.total ?? order?.total_amount ?? 0);
  const pd = parseFloat(order?.paid ?? order?.paid_amount ?? 0);
  const rem = Math.max(0, tot - pd);
  const delFee = parseFloat(order?.delivery_fee || order?.delivery || 0);
  const delMode = order?.delivery_payment_mode || 'DIRECT_TO_COURIER';

  const [fetchedAccounts, setFetchedAccounts] = useState([]);

  React.useEffect(() => {
    if (!order) return;
    if ((!accounts || !accounts.length) && (!window.accounts || !window.accounts.length)) {
      apiFetch('/api/accounts/list').then(r => r.json()).then(d => {
        const list = (d && Array.isArray(d.data)) ? d.data : (Array.isArray(d) ? d : []);
        if (list.length) setFetchedAccounts(list);
      }).catch(() => {});
    }
  }, [order, accounts]);

  const rawAccs = (accounts && accounts.length) ? accounts : (window.accounts || window.chartOfAccounts || fetchedAccounts);
  const treasuryAccounts = React.useMemo(() => {
    if (!rawAccs || !rawAccs.length) return [];
    const filtered = rawAccs.filter(a => {
      if (a.is_group === true || a.is_group === 'true') return false;
      const cat = String(a.account_category || a.category || '').toLowerCase();
      const type = String(a.account_type || a.type || '').toLowerCase();
      const code = String(a.account_code || a.code || a.id || '');
      const name = String(a.account_name || a.name || '');
      return (cat.includes('خزين') || cat.includes('صندوق') || cat.includes('بنك') || cat.includes('نقدي') || cat.includes('cash') || cat.includes('bank') || type.includes('asset') || type.includes('أصول') || code.startsWith('101') || code.startsWith('102') || code.startsWith('103') || code.startsWith('1') || code.startsWith('ACC-1') || name.includes('صندوق') || name.includes('خزينة') || name.includes('بنك') || name.includes('كاش') || name.includes('الكريمي'));
    });
    return filtered.length ? filtered : rawAccs.filter(a => !a.is_group);
  }, [rawAccs]);

  const defaultAccId = (treasuryAccounts[0] && (treasuryAccounts[0].id || treasuryAccounts[0].account_code)) || 'ACC-101-1';

  const [deliveryForm, setDeliveryForm] = useState({
    amount_collected: String(rem),
    discount: '0',
    account_id: defaultAccId,
    payment_method: 'نقد (كاش)',
    notes: ''
  });
  const [successData, setSuccessData] = useState(null);
  if (!order) return null;

  const handleConfirm = () => {
    onConfirmDelivery({
      order,
      deliveryForm,
      onSuccess: (data) => setSuccessData(data)
    });
  };

  const sendWhatsAppDeliveryGreeting = () => {
    const brandName = BrandService.getProfile().name;
    const cName = order.customer_name || 'العميل الكريم';
    const chName = order.child_name || 'المستفيدة';
    const pName = order.product_name || 'موديل تفصيل فاخر';
    const orderNo = order.order_no || order.id;
    const paidAmt = parseFloat(deliveryForm.amount_collected || 0);

    const msg = `👑 *${brandName}* 👑\n\nألف مبارك استلام الفستان لأميرتنا الجميلة *${chName}*! 🌸✨\n\n👗 *الموديل:* ${pName}\n📋 *رقم الطلب:* ${orderNo}\n${paidAmt > 0 ? `💰 *المبلغ المحصل عند التسليم:* ${paidAmt.toLocaleString()} ${currencyDisplay.split(' ')[0]}\n` : ''}✅ *حالة الطلب:* تم التسليم بالكامل وبأعلى معايير الجودة.\n\nيسعدنا دائماً خدمتكم وتجدد لقائكم معنا 💖`;

    const cust = (customers || []).find(c => (c.name && cName.includes(c.name)) || (cName && c.name && cName.includes(c.name)));
    const phone = (cust?.phone || cust?.['رقم الهاتف'] || '').replace(/[^0-9]/g, '');
    const waUrl = phone 
      ? `https://api.whatsapp.com/send?phone=${phone.startsWith('0') ? '967' + phone.substring(1) : (phone.startsWith('967') ? phone : '967' + phone)}&text=${encodeURIComponent(msg)}`
      : `https://api.whatsapp.com/send?text=${encodeURIComponent(msg)}`;
    window.open(waUrl, '_blank');
  };

  const inputCls = "w-full h-9 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-slate-100 text-xs font-medium outline-none focus:border-fuchsia-600";
  const labelCls = "block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs animate-fadeIn" dir="rtl">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] max-w-lg w-full overflow-hidden shadow-2xl border border-slate-200 dark:border-slate-700 text-right">
        {/* Header */}
        <div className="lp-crm-portal-header flex items-center justify-between px-5 py-3.5 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <span className="text-2xl">👑</span>
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100">تسليم فستان الأميرة والتحصيل النهائي</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">فاتورة رقم: {order.order_no || order.id}</p>
            </div>
          </div>
          <button onClick={onClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center font-bold text-xs cursor-pointer">✕</button>
        </div>

        {successData ? (
          <div className="p-5 space-y-3.5">
            <div className="p-5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-center space-y-2">
              <span className="text-4xl block animate-bounce">🎉</span>
              <h4 className="text-sm font-black text-emerald-900 dark:text-emerald-300">تم تسليم الفستان الملكي بنجاح!</h4>
              <p className="text-xs text-emerald-800 dark:text-emerald-400">
                تم تحصيل مبلغ <strong>{parseFloat(successData.collected_amount || deliveryForm.amount_collected).toLocaleString()} {currencyDisplay}</strong> وقيد الخزينة بنجاح.
              </p>
            </div>
            <button type="button" onClick={sendWhatsAppDeliveryGreeting} className="w-full py-3.5 px-4 rounded-xl bg-[#25D366] hover:bg-[#20bd5a] text-white font-black text-xs shadow-md transition flex items-center justify-center gap-2 cursor-pointer">
              <span>📲</span><span>إرسال بطاقة تهنئة التسليم للأميرة عبر واتساب 🌸</span>
            </button>
            <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift w-full h-9 rounded-full border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs transition cursor-pointer">
              إغلاق النافذة
            </button>
          </div>
        ) : (
          <div className="p-5 space-y-3">
            {/* Info Card */}
            <div className="p-3.5 rounded-2xl lp-crm-section-box bg-rose-50/70 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/40 space-y-1.5 text-xs">
              <div className="flex justify-between items-center">
                <span className="font-bold text-rose-700 dark:text-rose-400">👧 الأميرة: {order.child_name || 'الأميرة'}</span>
                <span className="text-slate-500 dark:text-slate-400">العميل: {order.customer_name}</span>
              </div>
              <div className="flex justify-between items-center text-[11px] pt-1 border-t border-rose-200/60 dark:border-rose-900/30">
                <span>👗 الموديل: <strong>{order.product_name}</strong></span>
                <span className="font-mono text-rose-700 dark:text-rose-400">الكمية: {order.qty || 1} قطعة</span>
              </div>
            </div>

            {/* Balances */}
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="p-2.5 lp-crm-section-box bg-slate-50 dark:bg-slate-800/80 rounded-2xl border border-slate-200 dark:border-slate-700">
                <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">الإجمالي</span>
                <span className="font-mono font-bold text-slate-900 dark:text-slate-100 mt-0.5 block">{tot.toLocaleString()}</span>
              </div>
              <div className="p-2.5 lp-crm-section-box bg-slate-50 dark:bg-slate-800/80 rounded-2xl border border-slate-200 dark:border-slate-700">
                <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">المسدد</span>
                <span className="font-mono font-bold text-teal-700 dark:text-cyan-400 mt-0.5 block">{pd.toLocaleString()}</span>
              </div>
              <div className="p-2.5 bg-amber-50 dark:bg-amber-950/40 rounded-xl border border-amber-200 dark:border-amber-900/50">
                <span className="text-[10.5px] text-amber-800 dark:text-amber-300 font-bold block">المتبقي</span>
                <span className="font-mono font-black text-rose-700 dark:text-rose-400 mt-0.5 block">{rem.toLocaleString()}</span>
              </div>
            </div>

            {delFee > 0 && (
              <div className="p-2.5 rounded-xl bg-purple-50/70 dark:bg-purple-950/30 border border-purple-200 dark:border-purple-800 text-xs flex justify-between items-center">
                <span className="font-semibold text-fuchsia-700 dark:text-purple-300">
                  {delMode === 'PREPAID_VIA_ATELIER' ? '🚚 رسوم التوصيل مسددة مسبقاً للأتيليه:' : '🛵 رسوم التوصيل تُدفع للسائق مباشرة:'}
                </span>
                <span className="font-mono font-bold text-slate-900 dark:text-slate-100">{delFee.toLocaleString()} {currencyDisplay.split(' ')[0]}</span>
              </div>
            )}

            {/* Form Fields */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>المبلغ المحصل الآن ({currencyDisplay.split(' ')[0]}) *</label>
                <input type="number" step="100" min="0" className={inputCls + " font-mono font-bold text-rose-700 text-center"} value={deliveryForm.amount_collected} onChange={e => setDeliveryForm({ ...deliveryForm, amount_collected: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>خصم إضافي إن وجد</label>
                <input type="number" step="100" min="0" className={inputCls + " font-mono text-center"} value={deliveryForm.discount} onChange={e => setDeliveryForm({ ...deliveryForm, discount: e.target.value })} />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>حساب الخزينة *</label>
                <select className={inputCls} value={deliveryForm.account_id || defaultAccId} onChange={e => setDeliveryForm({ ...deliveryForm, account_id: e.target.value })}>
                  {treasuryAccounts.length > 0 ? treasuryAccounts.map(acc => {
                    const val = acc.id || acc.account_code || acc.code;
                    const codeStr = acc.account_code || acc.code || acc.id;
                    const nameStr = acc.account_name || acc.name || codeStr;
                    return <option key={val} value={val}>{codeStr} - {nameStr}{acc.currency ? ` (${acc.currency})` : ''}</option>;
                  }) : (
                    <>
                      <option value="ACC-101-1">ACC-101-1 (101.1 - صندوق النقدية الرئيسي YER)</option>
                      <option value="ACC-102-1">ACC-102-1 (102.01 - حساب بنك اليمن والكويت)</option>
                    </>
                  )}
                </select>
              </div>
              <div>
                <label className={labelCls}>طريقة الدفع</label>
                <select className={inputCls} value={deliveryForm.payment_method} onChange={e => setDeliveryForm({ ...deliveryForm, payment_method: e.target.value })}>
                  <option value="نقد (كاش)">💵 نقد (كاش)</option>
                  <option value="تحويل كريمي">📲 تحويل كريمي</option>
                  <option value="شبكة / بطاقة">💳 شبكة / مدى</option>
                </select>
              </div>
            </div>

            <div>
              <label className={labelCls}>ملاحظات التسليم والتسوية</label>
              <input type="text" className={inputCls} value={deliveryForm.notes} onChange={e => setDeliveryForm({ ...deliveryForm, notes: e.target.value })} />
            </div>

            <div className="pt-2 flex items-center gap-2">
              <button type="button" disabled={submittingDelivery} onClick={handleConfirm} className="lp-brand-cta no-lift flex-1 h-9 px-4 rounded-full font-bold text-xs shadow-xs transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50">
                <span>{submittingDelivery ? 'جاري التسليم...' : '✅ تأكيد التسليم النهائي والترحيل المالي'}</span>
              </button>
              <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs transition cursor-pointer">
                إلغاء
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default OrderDeliveryModal;
