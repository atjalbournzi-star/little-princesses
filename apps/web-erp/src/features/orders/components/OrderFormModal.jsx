import React, { useState, useEffect } from 'react';
import { OrderTailoringAxesBar } from '../../../components/tailoring/OrderTailoringAxesBar.jsx';
import { OrderFormFinancials, DEPOSIT_METHODS } from './OrderFormFinancials.jsx';
import { getLocalTodayIso } from '../../../config/constants.js';
import { OrderPricing as _ext_OrderPricing } from '../hooks/useOrderPricing.js';
import { getCustomerName } from '../utils/orderUtils.js';
import { marketingAPI } from '../../../services/api/marketingApi.js';
import { useLocalDraft } from '../../../hooks/useLocalDraft.js';
export function OrderFormModal({
  isOpen, onClose, isEditing, editingOrderId, editingOrder,
  customers = [], products = [], campaigns = [], currencyDisplay = '',
  onSaveInvoice, onOpenQuote,
}) {
  const getCustName = getCustomerName || ((c) => c?.name || '');
  const todayStr = getLocalTodayIso();
  const OrderPricing = _ext_OrderPricing || {};
  const [customerName, setCustomerName] = useState(''), [childName, setChildName] = useState(''), [productName, setProductName] = useState(''), [selectedColor, setSelectedColor] = useState('');
  const [qty, setQty] = useState('1'), [deliveryFee, setDeliveryFee] = useState(''), [deliveryPaymentMode, setDeliveryPaymentMode] = useState('DIRECT_TO_COURIER');
  const [total, setTotal] = useState(''), [paid, setPaid] = useState(''), [paymentMethod, setPaymentMethod] = useState(DEPOSIT_METHODS[0]), [accountId, setAccountId] = useState(''), [notes, setNotes] = useState('');
  const [orderDate, setOrderDate] = useState(todayStr), [deliveryDate, setDeliveryDate] = useState(todayStr), [campaignId, setCampaignId] = useState(''), [isSubmitting, setIsSubmitting] = useState(false);
  const [itemMode, setItemMode] = useState('CATALOG_MTO'), [materialSource, setMaterialSource] = useState('WORKSHOP_STOCK'), [sizingMode, setSizingMode] = useState('CUSTOM'), [liveCampaigns, setLiveCampaigns] = useState(campaigns || []);
  const [customDesignTitle, setCustomDesignTitle] = useState(''), [customDesignImage, setCustomDesignImage] = useState(''), [sizeMatrixId, setSizeMatrixId] = useState(''), [sizeAdjustments, setSizeAdjustments] = useState({});
  const [custody, setCustody] = useState({ fabric_description: '', received_qty: '', unit: 'meter', condition_notes: '', reference_image: '' });
  const selectedCustomer = (customers || []).find((c) => (getCustName(c) || '').trim() === (customerName || '').trim());
  const availableChildren = selectedCustomer?.measurements || [];
  const selP = (products || []).find((p) => p.name === productName);
  const rawColors = selP?.colors || selP?.approved_colors || [];
  let approvedColors = Array.isArray(rawColors) ? rawColors : [];
  if (!Array.isArray(rawColors) && typeof rawColors === 'string') {
    try { approvedColors = JSON.parse(rawColors); } catch { approvedColors = rawColors.split(',').map((s) => s.trim()).filter(Boolean); }
  }
  useEffect(() => {
    if (isEditing && editingOrder) {
      let cName = editingOrder.customer_name || '', chName = editingOrder.child_name || '';
      if (!chName && cName.includes('(') && cName.endsWith(')')) {
        const m = cName.match(/^(.*)\s+\((.*)\)$/);
        if (m) { cName = m[1].trim(); chName = m[2].trim(); }
      }
      const dfVal = parseFloat(editingOrder.delivery_fee || editingOrder.delivery || 0);
      setCustomerName(cName); setChildName(chName); setProductName(editingOrder.product_name || '');
      setSelectedColor(editingOrder.selected_color || editingOrder.color || editingOrder.dress_color || '');
      setQty(String(editingOrder.qty || '1')); setDeliveryFee(dfVal > 0 ? String(dfVal) : '');
      setDeliveryPaymentMode(editingOrder.delivery_payment_mode || 'DIRECT_TO_COURIER');
      setTotal(String(editingOrder.total || editingOrder.total_amount || '')); setPaid(String(editingOrder.paid || editingOrder.paid_amount || ''));
      setPaymentMethod(editingOrder.payment_method || DEPOSIT_METHODS[0]); setAccountId(editingOrder.account_id || ''); setNotes(editingOrder.notes || '');
      setOrderDate(editingOrder.order_date ? String(editingOrder.order_date).split('T')[0] : todayStr);
      setDeliveryDate(editingOrder.delivery_date ? String(editingOrder.delivery_date).split('T')[0] : todayStr);
      setCampaignId(editingOrder.campaign_id || '');
    } else if (!isEditing) {
      setCustomerName(''); setChildName(''); setProductName(''); setSelectedColor(''); setQty('1'); setDeliveryFee('');
      setDeliveryPaymentMode('DIRECT_TO_COURIER'); setTotal(''); setPaid(''); setPaymentMethod(DEPOSIT_METHODS[0]); setAccountId(''); setNotes('');
      setOrderDate(todayStr); setDeliveryDate(todayStr); setCampaignId('');
      setItemMode('CATALOG_MTO'); setMaterialSource('WORKSHOP_STOCK'); setSizingMode('CUSTOM');
      setCustomDesignTitle(''); setCustomDesignImage(''); setSizeMatrixId(''); setSizeAdjustments({});
      setCustody({ fabric_description: '', received_qty: '', unit: 'meter', condition_notes: '', reference_image: '' });
    }
  }, [isEditing, editingOrder, todayStr]);
  useEffect(() => {
    if (isEditing || !selP) return;
    const child = availableChildren.find((c) => c.child_name === childName);
    if (child?.dress_color || child?.selected_color) setSelectedColor(child.dress_color || child.selected_color);
    else if (approvedColors.length && !selectedColor) setSelectedColor(approvedColors[0]);
    const tier = child?.estimated_age || (child && OrderPricing.resolveAgeTier ? OrderPricing.resolveAgeTier(child.dress_length || child.total_height) : null);
    const targetPrice = OrderPricing.resolveProductTierPrice ? OrderPricing.resolveProductTierPrice(selP, tier, child) : (parseFloat(selP.sell_price) || 0);
    const q = Math.max(1, parseInt(qty, 10) || 1), df = Math.max(0, parseFloat(deliveryFee) || 0);
    const totalAmt = (targetPrice * q) + (deliveryPaymentMode === 'PREPAID_VIA_ATELIER' ? df : 0);
    if (targetPrice > 0 || (deliveryPaymentMode === 'PREPAID_VIA_ATELIER' && df > 0)) setTotal(totalAmt.toString());
  }, [productName, childName, qty, deliveryFee, deliveryPaymentMode, isEditing, selP, availableChildren]);
  useEffect(() => {
    if (isEditing || !childName || !availableChildren.length) return;
    const child = availableChildren.find((c) => c.child_name === childName);
    if (child?.event_date) {
      const d = child.event_date.toString().split('T')[0];
      if (d && d.length === 10) setDeliveryDate(d);
    }
  }, [childName, isEditing, availableChildren]);
  useEffect(() => {
    if (!isOpen) return;
    let active = true;
    marketingAPI.getCampaigns().then((res) => { if (active && res?.success && Array.isArray(res.data)) setLiveCampaigns(res.data); }).catch(() => {});
    return () => { active = false; };
  }, [isOpen]);
  const { loadDraft, clearDraft } = useLocalDraft('order_form_new', { customerName, childName, productName, selectedColor, qty, deliveryFee, total, paid, notes, orderDate, deliveryDate }, { enabled: isOpen && !isEditing, isDirty: Boolean(customerName || productName || total || notes) });
  useEffect(() => {
    if (!isOpen || isEditing) return;
    const d = loadDraft();
    if (d && (d.customerName || d.productName || d.notes)) {
      if (d.customerName) setCustomerName(d.customerName); if (d.childName) setChildName(d.childName); if (d.productName) setProductName(d.productName);
      if (d.selectedColor) setSelectedColor(d.selectedColor); if (d.qty) setQty(d.qty); if (d.deliveryFee) setDeliveryFee(d.deliveryFee);
      if (d.total) setTotal(d.total); if (d.paid) setPaid(d.paid); if (d.notes) setNotes(d.notes); if (d.deliveryDate) setDeliveryDate(d.deliveryDate);
    }
  }, [isOpen, isEditing, loadDraft]);
  if (!isOpen) return null;
  const totalNum = Math.max(0, parseFloat(total) || 0), paidNum = Math.max(0, parseFloat(paid) || 0), remainingNum = Math.max(0, totalNum - paidNum);
  const isBespoke = itemMode === 'CUSTOM_BESPOKE';
  const useColorSelect = !isBespoke && approvedColors.length > 0;
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    setIsSubmitting(true);
    const selChild = (availableChildren || []).find((c) => c.child_name === childName);
    const prId = isBespoke ? '' : (selP?.id || selP?.product_id || '');
    const mImg = (isBespoke && customDesignImage) ? customDesignImage : (selP?.image_url || selP?.image || '');
    try {
      await onSaveInvoice({
        isEditing, editingOrderId,
        payload: {
          customer_id: selectedCustomer?.customer_id || selectedCustomer?.id || '', customer_name: customerName,
          child_id: selChild?.child_id || selChild?.id || '', child_name: childName, measurement_id: selChild?.id || selChild?.measurement_id || null,
          product_id: prId, model_id: prId, product_name: isBespoke ? (customDesignTitle || productName) : productName, model_image: mImg,
          selected_color: selectedColor, color: selectedColor, dress_color: selectedColor, qty, total, paid,
          payment_method: paymentMethod, account_id: accountId || undefined, notes: notes.trim(), delivery_fee: parseFloat(deliveryFee) || 0, delivery_payment_mode: deliveryPaymentMode,
          fabrics_data: selChild?.fabrics_breakdown || selChild?.bom_items || selChild?.fabrics_data || [],
          order_date: orderDate, delivery_date: deliveryDate, campaign_id: campaignId,
          item_mode: itemMode, material_source: materialSource, sizing_mode: sizingMode,
          custom_design_title: isBespoke ? customDesignTitle : '', size_matrix_id: sizingMode === 'STANDARD_SIZE' ? sizeMatrixId : '',
          size_adjustments_json: sizingMode === 'STANDARD_SIZE' ? sizeAdjustments : {}, standard_size_disclaimer: sizingMode === 'STANDARD_SIZE',
          custody: materialSource === 'CUSTOMER_CMT' ? custody : null, expected_updated_at: isEditing ? (editingOrder?.updated_at || undefined) : undefined,
        },
        resetForm: () => { clearDraft(); onClose && onClose(); },
      });
    } finally { setIsSubmitting(false); }
  };
  const inputCls = 'w-full h-9 px-3 rounded-xl border text-xs font-medium outline-none transition-all';
  const labelCls = 'block text-[11px] font-bold mb-1';
  return (
    <div className="lp-crm-portal-card rounded-[24px] border overflow-hidden flex flex-col max-h-[calc(100vh-5.25rem)]" dir="rtl">
      <div className="lp-crm-portal-header px-5 py-3 border-b flex items-center justify-between shrink-0">
        <h2 className="text-sm font-extrabold flex items-center gap-2" style={{ color: 'var(--lp-ws-text)' }}>
          <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
          </span>
          <span>{isEditing ? 'تعديل أمر البيع والتفصيل' : 'إصدار أمر بيع / طلب تفصيل جديد'}</span>
        </h2>
        <div className="flex items-center gap-3">
          <span className="text-[11px] font-semibold" style={{ color: 'var(--lp-ws-text-muted)' }}><span style={{ color: 'var(--lp-ws-danger)' }}>*</span> حقول إلزامية</span>
          {onClose && (
            <button type="button" onClick={onClose} aria-label="إغلاق" className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border flex items-center justify-center cursor-pointer">
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M6 18L18 6M6 6l12 12" /></svg>
            </button>
          )}
        </div>
      </div>
      <form onSubmit={handleSubmit} className="flex flex-col flex-1 min-h-0">
        <div className="flex-1 min-h-0 overflow-y-auto custom-scrollbar p-4 space-y-3">
          {!isEditing && OrderTailoringAxesBar && (
            <OrderTailoringAxesBar itemMode={itemMode} setItemMode={setItemMode} materialSource={materialSource} setMaterialSource={setMaterialSource} sizingMode={sizingMode} setSizingMode={setSizingMode} customDesignTitle={customDesignTitle} setCustomDesignTitle={setCustomDesignTitle} customDesignImage={customDesignImage} setCustomDesignImage={setCustomDesignImage} custody={custody} setCustody={setCustody} sizeMatrixId={sizeMatrixId} setSizeMatrixId={setSizeMatrixId} sizeAdjustments={sizeAdjustments} setSizeAdjustments={setSizeAdjustments} />
          )}
          <div className={`grid grid-cols-1 sm:grid-cols-2 ${isBespoke ? 'lg:grid-cols-3' : 'lg:grid-cols-4'} gap-3`}>
            <div>
              <label className={labelCls}>العميل من السجل <span style={{ color: 'var(--lp-ws-danger)' }}>*</span></label>
              <select value={customerName} onChange={(e) => { setCustomerName(e.target.value); setChildName(''); }} className={inputCls} required>
                <option value="">-- اختر العميل --</option>
                {(customers || []).map((c) => { const n = getCustName(c); return n ? <option key={c.customer_id || c.id || n} value={n}>{n}{c.phone ? ` (${c.phone})` : ''}</option> : null; })}
              </select>
            </div>
            <div>
              <label className={labelCls}>المستفيد / الابنة (اختياري)</label>
              <select value={childName} onChange={(e) => setChildName(e.target.value)} disabled={!availableChildren.length && !isEditing} className={`${inputCls} disabled:opacity-50`}>
                <option value="">-- اختر المستفيد --</option>
                {availableChildren.map((ch) => <option key={ch.id || ch.child_name} value={ch.child_name}>{ch.child_name} ({String(ch.wearer_type || '').toUpperCase() === 'SELF' ? 'شخصي' : (ch.estimated_age || 'تابع')})</option>)}
                {isEditing && childName && !availableChildren.find((c) => c.child_name === childName) && <option value={childName}>{childName}</option>}
              </select>
            </div>
            {!isBespoke && (
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-[11px] font-bold">الصنف / الموديل <span style={{ color: 'var(--lp-ws-danger)' }}>*</span></label>
                  {onOpenQuote && <button type="button" onClick={() => onOpenQuote(productName)} disabled={!productName} className="lp-crm-btn-secondary no-lift text-[10px] border px-2 py-0.5 rounded-full font-bold disabled:opacity-45 cursor-pointer">عرض السعر</button>}
                </div>
                <select value={productName} onChange={(e) => { setProductName(e.target.value); setSelectedColor(''); }} className={inputCls} required>
                  <option value="">-- اختر الصنف / الموديل --</option>
                  {(products || []).map((p) => <option key={p.id} value={p.name}>{p.name} ({(parseFloat(p.sell_price) || 0).toLocaleString('en-US')} {currencyDisplay})</option>)}
                </select>
              </div>
            )}
            <div>
              <label className={labelCls}>اللون المعتمد للطلب</label>
              {useColorSelect ? (
                <select value={selectedColor} onChange={(e) => setSelectedColor(e.target.value)} className={inputCls}>
                  <option value="">-- اختر اللون المعتمد --</option>
                  {approvedColors.map((c) => <option key={c} value={c}>{c}</option>)}
                  {selectedColor && !approvedColors.includes(selectedColor) && <option value={selectedColor}>{selectedColor}</option>}
                </select>
              ) : (
                <input type="text" value={selectedColor} onChange={(e) => setSelectedColor(e.target.value)} placeholder="اكتب اللون المعتمد" className={inputCls} />
              )}
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div><label className={labelCls}>تاريخ الفاتورة / الحجز</label><input type="date" lang="en-GB" dir="ltr" value={orderDate} onChange={(e) => setOrderDate(e.target.value)} className={inputCls} /></div>
            <div><label className={labelCls}>موعد التسليم المتوقع</label><input type="date" lang="en-GB" dir="ltr" value={deliveryDate} onChange={(e) => setDeliveryDate(e.target.value)} className={inputCls} /></div>
            <div>
              <label className={labelCls}>مصدر الطلب / الحملة</label>
              <select value={campaignId} onChange={(e) => setCampaignId(e.target.value)} className={inputCls}>
                <option value="">-- بدون حملة (مبيعات مباشرة) --</option>
                {(liveCampaigns?.length ? liveCampaigns : campaigns || []).filter((c) => ['نشط', 'active', 'Active'].includes(c.status) || !c.status || (c.campaign_id || c.id || c.campaign_no) === campaignId).map((c) => { const cid = c.campaign_id || c.id || c.campaign_no; return <option key={cid} value={cid}>{c.campaign_name} ({c.platform})</option>; })}
              </select>
            </div>
          </div>
          <OrderFormFinancials currencyDisplay={currencyDisplay} deliveryPaymentMode={deliveryPaymentMode} setDeliveryPaymentMode={setDeliveryPaymentMode} deliveryFee={deliveryFee} setDeliveryFee={setDeliveryFee} qty={qty} setQty={setQty} total={total} setTotal={setTotal} paid={paid} setPaid={setPaid} paidNum={paidNum} paymentMethod={paymentMethod} setPaymentMethod={setPaymentMethod} accountId={accountId} setAccountId={setAccountId} notes={notes} setNotes={setNotes} inputCls={inputCls} labelCls={labelCls} />
        </div>
        <div className="lp-crm-portal-footer px-5 py-3 border-t flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3 text-[11px] font-bold flex-wrap">
            <span style={{ color: 'var(--lp-ws-text-muted)' }}>الإجمالي: <b dir="ltr" className="font-mono tabular-nums" style={{ color: 'var(--lp-ws-text)' }}>{totalNum.toLocaleString('en-US')} {currencyDisplay}</b></span>
            <span style={{ color: 'var(--lp-ws-text-muted)' }}>المدفوع: <b dir="ltr" className="font-mono tabular-nums" style={{ color: 'var(--lp-ws-success)' }}>{paidNum.toLocaleString('en-US')} {currencyDisplay}</b></span>
            <span style={{ color: 'var(--lp-ws-text-muted)' }}>المتبقي: <b dir="ltr" className="font-mono tabular-nums" style={{ color: remainingNum === 0 && totalNum > 0 ? 'var(--lp-ws-success)' : 'var(--lp-ws-danger)' }}>{remainingNum === 0 && totalNum > 0 ? 'مسدد بالكامل' : `${remainingNum.toLocaleString('en-US')} ${currencyDisplay}`}</b></span>
          </div>
          <div className="flex items-center gap-2">
            {onClose && <button type="button" onClick={onClose} className="lp-crm-btn-secondary no-lift h-9 px-5 rounded-full font-bold text-xs border cursor-pointer">إلغاء</button>}
            <button type="submit" disabled={isSubmitting} className="lp-brand-cta no-lift h-9 px-6 rounded-full font-bold text-xs shadow-xs cursor-pointer disabled:opacity-60">
              {isSubmitting ? 'جاري الاعتماد...' : (isEditing ? 'حفظ تعديلات الطلب' : 'اعتماد وحفظ الطلب')}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
export default OrderFormModal;
