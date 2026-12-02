import React, { useState, useEffect } from 'react';
import { OrderTailoringAxesBar } from '../../../components/tailoring/OrderTailoringAxesBar.jsx';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { OrderPricing as _ext_OrderPricing } from '../hooks/useOrderPricing.js';
import { getCustomerName } from '../utils/orderUtils.js';
import { InputSanitizers } from '../../../utils/inputSanitizers.js';
import { marketingAPI } from '../../../services/api/marketingApi.js';
// src/features/orders/components/OrderFormModal.jsx
export function OrderFormModal({
  isOpen, onClose, isEditing, editingOrderId, editingOrder,
  customers = [], products = [], campaigns = [], currencyDisplay = "YER ريال",
  onSaveInvoice, onOpenQuote
}) {
  const getCustName = getCustomerName || ((c) => c?.name || '');
  const todayStr = typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10);
  const OrderPricing = _ext_OrderPricing || {};
  const [customerName, setCustomerName] = useState(""), [childName, setChildName] = useState(""), [productName, setProductName] = useState(""), [selectedColor, setSelectedColor] = useState("");
  const [qty, setQty] = useState("1"), [deliveryFee, setDeliveryFee] = useState("0"), [deliveryPaymentMode, setDeliveryPaymentMode] = useState("DIRECT_TO_COURIER");
  const [total, setTotal] = useState(""), [paid, setPaid] = useState(""), [orderDate, setOrderDate] = useState(todayStr), [deliveryDate, setDeliveryDate] = useState(todayStr), [campaignId, setCampaignId] = useState(""), [isSubmitting, setIsSubmitting] = useState(false);
  const [itemMode, setItemMode] = useState("CATALOG_MTO"), [materialSource, setMaterialSource] = useState("WORKSHOP_STOCK"), [sizingMode, setSizingMode] = useState("CUSTOM"), [liveCampaigns, setLiveCampaigns] = useState(campaigns || []);
  const [customDesignTitle, setCustomDesignTitle] = useState(""), [customDesignImage, setCustomDesignImage] = useState(""), [sizeMatrixId, setSizeMatrixId] = useState(""), [sizeAdjustments, setSizeAdjustments] = useState({});
  const [custody, setCustody] = useState({ fabric_description: "", received_qty: "", unit: "meter", condition_notes: "", reference_image: "" });
  const selectedCustomer = (customers || []).find(c => (getCustName(c) || "").trim() === (customerName || "").trim());
  const availableChildren = selectedCustomer?.measurements || [];
  const selP = (products || []).find(p => p.name === productName);
  const rawColors = selP?.colors || selP?.approved_colors || [];
  let approvedColors = Array.isArray(rawColors) ? rawColors : [];
  if (!Array.isArray(rawColors) && typeof rawColors === 'string') { try { approvedColors = JSON.parse(rawColors); } catch(e) { approvedColors = rawColors.split(',').map(s=>s.trim()).filter(Boolean); } }
  useEffect(() => {
    if (isEditing && editingOrder) {
      let cName = editingOrder.customer_name || "", chName = editingOrder.child_name || "";
      if (!chName && cName.includes("(") && cName.endsWith(")")) {
        const m = cName.match(/^(.*)\s+\((.*)\)$/);
        if (m) { cName = m[1].trim(); chName = m[2].trim(); }
      }
      setCustomerName(cName); setChildName(chName); setProductName(editingOrder.product_name || "");
      setSelectedColor(editingOrder.selected_color || editingOrder.color || editingOrder.dress_color || "");
      setQty(String(editingOrder.qty || "1")); setDeliveryFee(String(editingOrder.delivery_fee || editingOrder.delivery || "0"));
      setDeliveryPaymentMode(editingOrder.delivery_payment_mode || "DIRECT_TO_COURIER");
      setTotal(String(editingOrder.total || editingOrder.total_amount || "0")); setPaid(String(editingOrder.paid || editingOrder.paid_amount || "0"));
      setOrderDate(editingOrder.order_date ? String(editingOrder.order_date).split("T")[0] : todayStr);
      setDeliveryDate(editingOrder.delivery_date ? String(editingOrder.delivery_date).split("T")[0] : todayStr);
      setCampaignId(editingOrder.campaign_id || "");
    } else if (!isEditing) {
      setCustomerName(""); setChildName(""); setProductName(""); setSelectedColor(""); setQty("1"); setDeliveryFee("0");
      setDeliveryPaymentMode("DIRECT_TO_COURIER"); setTotal(""); setPaid(""); setOrderDate(todayStr); setDeliveryDate(todayStr); setCampaignId("");
      setItemMode("CATALOG_MTO"); setMaterialSource("WORKSHOP_STOCK"); setSizingMode("CUSTOM"); setCustomDesignTitle(""); setCustomDesignImage(""); setSizeMatrixId(""); setSizeAdjustments({});
      setCustody({ fabric_description: "", received_qty: "", unit: "meter", condition_notes: "", reference_image: "" });
    }
  }, [isEditing, editingOrder, todayStr]);
  useEffect(() => {
    if (isEditing) return;
    if (!selP) return;
    const child = availableChildren.find(c => c.child_name === childName);
    if (child?.dress_color || child?.selected_color) {
      setSelectedColor(child.dress_color || child.selected_color);
    } else if (approvedColors.length && !selectedColor) {
      setSelectedColor(approvedColors[0]);
    }
    const tier = child?.estimated_age || (child && OrderPricing.resolveAgeTier ? OrderPricing.resolveAgeTier(child.dress_length || child.total_height) : null);
    const targetPrice = OrderPricing.resolveProductTierPrice ? OrderPricing.resolveProductTierPrice(selP, tier, child) : (parseFloat(selP.sell_price) || 0);
    const q = Math.max(1, parseInt(qty, 10) || 1);
    const df = Math.max(0, parseFloat(deliveryFee) || 0);
    const isPrepaid = deliveryPaymentMode === "PREPAID_VIA_ATELIER";
    const totalAmt = (targetPrice * q) + (isPrepaid ? df : 0);
    if (targetPrice > 0 || (isPrepaid && df > 0)) setTotal(totalAmt.toString());
  }, [productName, childName, qty, deliveryFee, deliveryPaymentMode, isEditing, selP, availableChildren]);
  useEffect(() => {
    if (isEditing || !childName || !availableChildren.length) return;
    const child = availableChildren.find(c => c.child_name === childName);
    if (child?.event_date) {
      const d = child.event_date.toString().split("T")[0];
      if (d && d.length === 10) setDeliveryDate(d);
    }
  }, [childName, isEditing, availableChildren]);
  useEffect(() => {
    if (!isOpen) return;
    let active = true;
    marketingAPI.getCampaigns().then((res) => {
      if (active && res?.success && Array.isArray(res.data)) setLiveCampaigns(res.data);
    }).catch(() => {});
    return () => { active = false; };
  }, [isOpen]);
  if (!isOpen) return null;
  const totalNum = Math.max(0, parseFloat(total) || 0), paidNum = Math.max(0, parseFloat(paid) || 0), remainingNum = Math.max(0, totalNum - paidNum);
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    setIsSubmitting(true);
    const selChild = (availableChildren || []).find(c => c.child_name === childName);
    const cId = selectedCustomer?.customer_id || selectedCustomer?.id || '';
    const chId = selChild?.child_id || selChild?.id || '';
    const mId = selChild?.id || selChild?.measurement_id || '';
    const prId = itemMode === "CUSTOM_BESPOKE" ? "" : (selP?.id || selP?.product_id || "");
    const mImg = (itemMode === "CUSTOM_BESPOKE" && customDesignImage) ? customDesignImage : (selP?.image_url || selP?.image || "");
    const fbData = selChild?.fabrics_breakdown || selChild?.bom_items || selChild?.fabrics_data || [];
    const finalProdName = itemMode === "CUSTOM_BESPOKE" ? (customDesignTitle || productName) : productName;
    try {
      await onSaveInvoice({
        isEditing, editingOrderId,
        payload: {
          customer_id: cId, customer_name: customerName, child_id: chId, child_name: childName,
          measurement_id: mId, product_id: prId, model_id: prId, product_name: finalProdName, model_image: mImg,
          selected_color: selectedColor, color: selectedColor, dress_color: selectedColor, qty, total, paid,
          delivery_fee: parseFloat(deliveryFee) || 0, delivery_payment_mode: deliveryPaymentMode,
          fabrics_data: fbData, order_date: orderDate, delivery_date: deliveryDate, campaign_id: campaignId,
          item_mode: itemMode, material_source: materialSource, sizing_mode: sizingMode,
          custom_design_title: itemMode === "CUSTOM_BESPOKE" ? customDesignTitle : "",
          size_matrix_id: sizingMode === "STANDARD_SIZE" ? sizeMatrixId : "",
          size_adjustments_json: sizingMode === "STANDARD_SIZE" ? sizeAdjustments : {},
          standard_size_disclaimer: sizingMode === "STANDARD_SIZE",
          custody: materialSource === "CUSTOMER_CMT" ? custody : null
        },
        resetForm: onClose
      });
    } finally {
      setIsSubmitting(false);
    }
  };
  const inputCls = "w-full h-11 px-3.5 py-2.5 rounded-xl border border-[#E8E5EA] dark:border-slate-700 bg-white dark:bg-slate-900 text-[#25232A] dark:text-slate-100 text-xs font-medium focus:border-[#B0005A] focus:ring-2 focus:ring-[#FCE8F2] outline-none transition-all";
  const labelCls = "block text-xs font-semibold text-[#25232A] dark:text-slate-200 mb-1.5";
  return (
    <div className="bg-white dark:bg-[#0f172a] rounded-2xl border border-[#E8E5EA] dark:border-slate-800 shadow-2xs overflow-hidden" dir="rtl">
      <div className="px-6 py-4 border-b border-[#E8E5EA] dark:border-slate-800 flex items-center justify-between bg-gradient-to-r from-white via-[#FAFAFB] to-white dark:from-[#0f172a] dark:to-[#0f172a]">
        <h2 className="text-sm font-bold text-[#25232A] dark:text-slate-100 flex items-center gap-2">
          <span className="text-[#B0005A]">📄</span>
          {isEditing ? "تعديل بيانات الفاتورة والطلب" : "إصدار أمر بيع / فاتورة جديدة"}
        </h2>
        <div className="flex items-center gap-3">
          <span className="text-xs text-[#6F6B75] dark:text-slate-400"><span className="text-[#D64545] font-bold">*</span> الحقول الإلزامية</span>
          {onClose && <button type="button" onClick={onClose} className="text-gray-400 hover:text-gray-600 font-bold text-sm cursor-pointer">✕</button>}
        </div>
      </div>
      <form onSubmit={handleSubmit} className="p-5 space-y-4">
        {!isEditing && OrderTailoringAxesBar && (
          <OrderTailoringAxesBar
            itemMode={itemMode} setItemMode={setItemMode} materialSource={materialSource} setMaterialSource={setMaterialSource}
            sizingMode={sizingMode} setSizingMode={setSizingMode} customDesignTitle={customDesignTitle} setCustomDesignTitle={setCustomDesignTitle}
            customDesignImage={customDesignImage} setCustomDesignImage={setCustomDesignImage} custody={custody} setCustody={setCustody}
            sizeMatrixId={sizeMatrixId} setSizeMatrixId={setSizeMatrixId} sizeAdjustments={sizeAdjustments} setSizeAdjustments={setSizeAdjustments}
          />
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className={labelCls}>اختر العميل من السجل <span className="text-[#D64545] font-bold">*</span></label>
            <select value={customerName} onChange={e => { setCustomerName(e.target.value); setChildName(""); }} className={inputCls} required>
              <option value="">-- اختر العميل --</option>
              {(customers || []).map(c => { const n = getCustName(c); return n ? <option key={c.customer_id || c.id || n} value={n}>{n}{c.phone ? ` (${c.phone})` : ""}</option> : null; })}
            </select>
          </div>
          <div>
            <label className={labelCls}>المستفيد / المقاس (اختياري)</label>
            <select value={childName} onChange={e => setChildName(e.target.value)} disabled={(!availableChildren.length && !isEditing) || sizingMode !== "CUSTOM"} className={inputCls + " disabled:opacity-50"}>
              <option value="">-- اختر المستفيد / المقاس --</option>
              {availableChildren.map(ch => <option key={ch.id || ch.child_name} value={ch.child_name}>{ch.child_name} ({String(ch.wearer_type || "").toUpperCase() === "SELF" ? "شخصي" : (ch.estimated_age || "تابع")})</option>)}
              {isEditing && childName && !availableChildren.find(c => c.child_name === childName) && <option value={childName}>{childName}</option>}
            </select>
          </div>
          {itemMode !== "CUSTOM_BESPOKE" && (
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-semibold text-[#25232A] dark:text-slate-200">الصنف / الموديل <span className="text-[#D64545] font-bold">*</span></label>
                {onOpenQuote && <button type="button" onClick={() => onOpenQuote(productName)} disabled={!productName} className="text-[10px] bg-[#E2F5F7] dark:bg-cyan-950/50 text-[#007F8C] dark:text-cyan-300 border border-[#C5ECF0] px-2 py-0.5 rounded-md hover:bg-[#C5ECF0] font-bold disabled:opacity-50 cursor-pointer">📋 عرض السعر</button>}
              </div>
              <select value={productName} onChange={e => { setProductName(e.target.value); setSelectedColor(""); }} className={inputCls} required={itemMode !== "CUSTOM_BESPOKE"}>
                <option value="">-- اختر الصنف / الموديل --</option>
                {(products || []).map(p => <option key={p.id} value={p.name}>{p.name} ({(parseFloat(p.sell_price) || 0).toLocaleString("en-US")} {currencyDisplay})</option>)}
              </select>
            </div>
          )}
          <div>
            <label className={labelCls}>اللون المعتمد للطلب</label>
            <select value={selectedColor} onChange={e => setSelectedColor(e.target.value)} className={inputCls}>
              <option value="">-- اختر اللون المعتمد --</option>
              {approvedColors.map(c => <option key={c} value={c}>{c}</option>)}
              {selectedColor && !approvedColors.includes(selectedColor) && <option value={selectedColor}>{selectedColor}</option>}
            </select>
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div><label className={labelCls}>تاريخ الفاتورة / الحجز 📅</label><input type="date" lang="en-GB" dir="ltr" value={orderDate} onChange={e => setOrderDate(e.target.value)} className={inputCls} /></div>
          <div><label className={labelCls}>موعد التسليم المتوقع 📅</label><input type="date" lang="en-GB" dir="ltr" value={deliveryDate} onChange={e => setDeliveryDate(e.target.value)} className={inputCls} /></div>
          <div><label className={labelCls}>مصدر الطلب / الحملة 📢</label>
            <select value={campaignId} onChange={e => setCampaignId(e.target.value)} className={inputCls}>
              <option value="">-- بدون حملة (مبيعات مباشرة) --</option>
              {(liveCampaigns?.length ? liveCampaigns : campaigns || []).filter(c => ['نشط', 'active', 'Active'].includes(c.status) || !c.status || (c.campaign_id || c.id || c.campaign_no) === campaignId).map(c => { const cid = c.campaign_id || c.id || c.campaign_no; return <option key={cid} value={cid}>{c.campaign_name} ({c.platform})</option>; })}
            </select>
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-3 rounded-xl bg-purple-50/50 dark:bg-slate-800/40 border border-[#E5CEE7] dark:border-slate-700">
          <div><label className={labelCls}>طريقة دفع رسوم التوصيل 🚚</label><select value={deliveryPaymentMode} onChange={e => setDeliveryPaymentMode(e.target.value)} className={inputCls}><option value="DIRECT_TO_COURIER">🛵 دفع مباشر للسائق عند الاستلام (لا يضاف للفاتورة)</option><option value="PREPAID_VIA_ATELIER">🚚 مدفوع مسبقاً للأتيليه (يضاف لإجمالي الفاتورة)</option></select></div>
          <div><label className={labelCls}>رسوم التوصيل ({currencyDisplay})</label><input type="number" step="0.01" min="0" inputMode="decimal" data-numeric="decimal" value={deliveryFee} onChange={e => setDeliveryFee(InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} className={inputCls + " text-center font-mono font-bold"} /></div>
        </div>
        <div className="grid grid-cols-3 gap-4">
          <div><label className={labelCls}>الكمية (عدد)</label><input type="number" min="1" inputMode="numeric" data-numeric="int" value={qty} onChange={e => setQty(InputSanitizers ? InputSanitizers.sanitizeInteger(e.target.value) : e.target.value)} className={inputCls + " text-center font-mono font-bold"} /></div>
          <div><label className={labelCls}>الإجمالي الكلي ({currencyDisplay})</label><input type="number" step="0.01" min="0" inputMode="decimal" data-numeric="decimal" value={total} onChange={e => setTotal(InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} className={inputCls + " text-center font-mono font-bold"} /></div>
          <div><label className={labelCls}>المدفوع / العربون ({currencyDisplay})</label><input type="number" step="0.01" min="0" inputMode="decimal" data-numeric="decimal" value={paid} onChange={e => setPaid(InputSanitizers ? InputSanitizers.sanitizeDecimal(e.target.value) : e.target.value)} className={inputCls + " text-center font-mono font-bold text-[#007F8C]"} /></div>
        </div>
        {(totalNum > 0 || paidNum > 0) && (
          <div className={`flex items-center justify-between px-5 py-3 rounded-xl font-bold text-xs border ${remainingNum === 0 ? "bg-[#E2F5F7] border-[#C5ECF0] text-[#007F8C]" : "bg-[#FFF1DC] border-[#FFE4B9] text-[#C97300]"}`}>
            <span>المبلغ المتبقي المحسوب لحظياً ⚡</span>
            <span className="font-mono text-sm">{remainingNum === 0 ? "مسدد بالكامل ✅" : `${remainingNum.toLocaleString("en-US")} ${currencyDisplay}`}</span>
          </div>
        )}
        <div className="flex justify-end pt-2 gap-2">
          {onClose && <button type="button" onClick={onClose} className="px-6 py-3 rounded-xl font-bold text-xs bg-gray-100 dark:bg-slate-800 text-gray-700 dark:text-slate-300 hover:bg-gray-200 transition cursor-pointer">إلغاء</button>}
          <button type="submit" disabled={isSubmitting} className="w-full sm:w-auto px-8 py-3 rounded-xl font-bold text-xs text-white bg-[#B0005A] hover:bg-[#8E0049] transition shadow-xs flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60"><span>{isSubmitting ? "جاري الحفظ..." : (isEditing ? "حفظ تعديلات الفاتورة" : "حفظ الفاتورة وتوليد QR Code")}</span></button>
        </div>
      </form>
    </div>
  );
}
export default OrderFormModal;
