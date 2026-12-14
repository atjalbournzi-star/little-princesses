import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState } from 'react';
import { formatApiError } from '../../../services/api/apiCore.js';
import { salesAPI } from '../../../services/api/ordersApi.js';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/orders/hooks/useOrderActions.js
export function useOrderActions({ orders, setOrders, showToast, currencyDisplay, openCustomerMessageModal }) {
  const [submittingDelivery, setSubmittingDelivery] = useState(false), [scanDeliveryLoading, setScanDeliveryLoading] = useState(false);
  const [submittingAlteration, setSubmittingAlteration] = useState(false), [isSubmittingPOS, setIsSubmittingPOS] = useState(false);

  // ── حفظ أو تعديل الفاتورة ──
  const handleSaveInvoice = async ({ isEditing, editingOrderId, payload, resetForm }) => {
    if (!payload.customer_name) return showToast("يرجى اختيار العميل أولاً ⚠️", "error");
    if (!payload.product_name && payload.item_mode !== "CUSTOM_BESPOKE") return showToast("يرجى اختيار الموديل أولاً ⚠️", "error");
    if (payload.item_mode === "CUSTOM_BESPOKE" && !payload.custom_design_title && !payload.product_name) return showToast("يرجى إدخال عنوان التصميم الخاص ⚠️", "error");

    const tot = Math.max(0, parseFloat(payload.total) || 0);
    const pd = Math.max(0, parseFloat(payload.paid) || 0);
    const rem = Math.max(0, tot - pd);

    if (isEditing) {
      const updatedOrd = {
        id: editingOrderId, customer_id: payload.customer_id, customer_name: payload.customer_name,
        child_id: payload.child_id, child_name: payload.child_name, measurement_id: payload.measurement_id,
        product_id: payload.product_id, model_id: payload.model_id, product_name: payload.product_name,
        selected_color: payload.selected_color || payload.color || '', color: payload.selected_color || payload.color || '',
        model_image: payload.model_image || '', fabrics_data: payload.fabrics_data || [],
        qty: parseInt(payload.qty || 1), order_date: payload.order_date, delivery_date: payload.delivery_date, total: tot, paid: pd, remaining: rem,
        delivery_fee: parseFloat(payload.delivery_fee) || 0, delivery_payment_mode: payload.delivery_payment_mode || 'DIRECT_TO_COURIER',
        payment_method: payload.payment_method || 'نقد (كاش)', account_id: payload.account_id || '', notes: payload.notes || '', campaign_id: payload.campaign_id, currency: currencyDisplay
      };
      setOrders && setOrders(orders.map(o => o.id === editingOrderId ? { ...o, ...updatedOrd } : o));
      try {
        if (salesAPI?.updateOrder) await salesAPI.updateOrder(editingOrderId, updatedOrd);
        else await apiFetch('/api/sales/orders/update', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(updatedOrd) });
        showToast("تم تحديث الفاتورة في سوبابيز بنجاح 💾", "success");
      } catch { showToast("تم الحفظ محلياً ☁️"); }
      resetForm && resetForm();
    } else {
      const ordCurrCode = CurrencyService ? CurrencyService.normalizeCode(currencyDisplay) : 'YER';
      const ordRate = CurrencyService ? CurrencyService.getRate(ordCurrCode) : 1.0;
      const baseTot = CurrencyService ? CurrencyService.toBase(tot, ordCurrCode, ordRate) : { base_amount: tot };
      const basePd = CurrencyService ? CurrencyService.toBase(pd, ordCurrCode, ordRate) : { base_amount: pd };

      const newOrd = {
        id: '', order_no: '', customer_id: payload.customer_id, customer_name: payload.customer_name,
        child_id: payload.child_id, child_name: payload.child_name, measurement_id: payload.measurement_id,
        product_id: payload.product_id, model_id: payload.model_id, product_name: payload.product_name,
        selected_color: payload.selected_color || payload.color || '', color: payload.selected_color || payload.color || '',
        model_image: payload.model_image || '', fabrics_data: payload.fabrics_data || [],
        qty: parseInt(payload.qty || 1), order_date: payload.order_date, delivery_date: payload.delivery_date, total: tot, paid: pd, remaining: rem,
        delivery_fee: parseFloat(payload.delivery_fee) || 0, delivery_payment_mode: payload.delivery_payment_mode || 'DIRECT_TO_COURIER',
        payment_method: payload.payment_method || 'نقد (كاش)', account_id: payload.account_id || '', notes: payload.notes || '', currency: ordCurrCode, exchange_rate: ordRate, base_total: baseTot.base_amount, base_paid: basePd.base_amount,
        campaign_id: payload.campaign_id, status: "قيد الخياطة 🪡",
        item_mode: payload.item_mode || "CATALOG_MTO", material_source: payload.material_source || "WORKSHOP_STOCK",
        sizing_mode: payload.sizing_mode || "CUSTOM", custom_design_title: payload.custom_design_title || "",
        size_matrix_id: payload.size_matrix_id || "", size_adjustments_json: payload.size_adjustments_json || {},
        standard_size_disclaimer: Boolean(payload.standard_size_disclaimer), custody: payload.custody || null,
        items: [{ product_id: payload.product_id, model_id: payload.model_id, measurement_id: payload.measurement_id, product_name: payload.product_name, selected_color: payload.selected_color || payload.color || '', quantity: parseInt(payload.qty || 1), unit_price: tot / Math.max(1, parseInt(payload.qty || 1)), total_price: tot, fabrics_data: payload.fabrics_data || [], item_mode: payload.item_mode || "CATALOG_MTO", material_source: payload.material_source || "WORKSHOP_STOCK", sizing_mode: payload.sizing_mode || "CUSTOM", custom_design_title: payload.custom_design_title || "", size_matrix_id: payload.size_matrix_id || "", size_adjustments_json: payload.size_adjustments_json || {}, standard_size_disclaimer: Boolean(payload.standard_size_disclaimer), custody: payload.custody || null }]
      };

      let officialOrd = newOrd;
      try {
        let res = null;
        if (salesAPI?.createOrder) res = await salesAPI.createOrder(newOrd);
        else if (typeof callGAS === 'function') res = await Promise.resolve({ success: false });
        if (!res || res.success === false || res.error) {
          throw new Error(res?.error || res?.message || 'تعذر حفظ الفاتورة على الخادم');
        }
        const savedOrd = (res && (res.data || res.order)) || {};
        officialOrd = { ...newOrd, ...savedOrd, order_no: savedOrd.order_no || newOrd.order_no, id: savedOrd.id || newOrd.id };
        setOrders && setOrders(prev => [officialOrd, ...(prev || []).filter(o => o.id !== newOrd.id && o.order_no !== newOrd.order_no)]);
        showToast(res?.message || `تم إصدار وحفظ الفاتورة (${officialOrd.order_no}) سحابياً ☁️📄`);
        openCustomerMessageModal && openCustomerMessageModal(officialOrd);
        resetForm && resetForm();
      } catch (err) {
        const msg = formatApiError ? formatApiError(err) : (err?.message || 'تعذّر الاتصال بالخادم حالياً، بياناتك ما زالت محفوظة في النموذج — يرجى إعادة المحاولة');
        showToast(msg, 'error');
      }
    }
  };

  // ── تحديث حالة الطلب ──
  const handleUpdateStatus = async (orderId, newStatus) => {
    const oldOrder = (orders || []).find(o => o.id === orderId);
    const prevStatus = oldOrder ? (oldOrder.status || oldOrder.production_status) : null;
    setOrders && setOrders(orders.map(o => o.id === orderId ? { ...o, status: newStatus, production_status: newStatus } : o));
    try {
      let resData = null;
      if (salesAPI?.updateOrder) resData = await salesAPI.updateOrder(orderId, { status: newStatus, production_status: newStatus });
      else {
        const res = await apiFetch('/api/sales/orders/update', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: orderId, status: newStatus, production_status: newStatus }) });
        resData = await res.json();
      }
      if (resData && resData.success === false) {
        if (prevStatus) setOrders && setOrders(orders.map(o => o.id === orderId ? { ...o, status: prevStatus, production_status: prevStatus } : o));
        return showToast(resData.error || "تعذر تغيير الحالة ⚠️", "error");
      }
      showToast("تم تحديث حالة الفاتورة والمرحلة بنجاح 🔄", "success");
    } catch (err) {
      if (prevStatus) setOrders && setOrders(orders.map(o => o.id === orderId ? { ...o, status: prevStatus, production_status: prevStatus } : o));
      showToast(err.message || "خطأ في التحديث", "error");
    }
  };

  // ── حذف طلب ──
  const handleDelete = async (orderId) => {
    if (!confirm("هل أنت متأكد من حذف هذا الطلب نهائياً؟ 🗑️")) return;
    setOrders && setOrders(orders.filter(o => o.id !== orderId));
    try {
      if (salesAPI?.deleteOrder) await salesAPI.deleteOrder(orderId);
      else if (typeof callGAS === 'function') await Promise.resolve({ success: false });
      showToast("تم الحذف 🗑️");
    } catch { showToast("خطأ في الحذف", "error"); }
  };

  // ── دورة التسليم النهائي والتحصيل وقيد الخزينة ──
  const handleConfirmDelivery = async ({ order, deliveryForm, onSuccess }) => {
    if (!order) return;
    setSubmittingDelivery(true);
    const orderNo = order.order_no || order.id;
    const amt = parseFloat(deliveryForm.amount_collected || 0);
    const disc = parseFloat(deliveryForm.discount || 0);

    try {
      const res = await apiFetch('/api/sales/orders/deliver-and-settle', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          order_id: orderNo, amount_collected: amt, discount: disc,
          account_id: deliveryForm.account_id, payment_method: deliveryForm.payment_method, notes: deliveryForm.notes
        })
      }).then(r => r.json());

      if (res.success) {
        showToast(res.message || 'تم تسليم الفستان والتحصيل بنجاح 👑🎉', 'success');
        setOrders && setOrders(orders.map(o => (o.order_no === orderNo || o.id === orderNo) ? {
          ...o, status: 'تم التسليم للعميل ✔️', production_status: 'DELIVERED',
          paid: (parseFloat(o.paid || 0) + amt), paid_amount: (parseFloat(o.paid_amount || 0) + amt),
          remaining: Math.max(0, (parseFloat(o.total || o.total_amount || 0) - disc) - (parseFloat(o.paid || o.paid_amount || 0) + amt))
        } : o));
        ['erp:ordersChanged', 'erp:vouchersChanged', 'erp:accountsChanged', 'erp:customersChanged'].forEach(ev => window.dispatchEvent(new CustomEvent(ev)));
        onSuccess && onSuccess(res.data || { order_no: orderNo, collected_amount: amt });
      } else {
        showToast(res.error || 'فشلت عملية التسليم والتحصيل ❌', 'error');
      }
    } catch (err) {
      showToast('خطأ أثناء التسليم: ' + err.message, 'error');
    } finally {
      setSubmittingDelivery(false);
    }
  };

  // ── التسليم السريع بالمسح (Scan-to-Deliver) ──
  const handleConfirmScanDelivery = async ({ scannedOrder, scanCollectRemaining, accountId, paymentMethod, onSuccess }) => {
    if (!scannedOrder) return;
    setScanDeliveryLoading(true);
    try {
      const orderNo = scannedOrder.order_no || scannedOrder.id;
      const rem = Math.max(0, (parseFloat(scannedOrder.total ?? scannedOrder.total_amount) || 0) - (parseFloat(scannedOrder.paid ?? scannedOrder.paid_amount) || 0));
      const collectAmt = scanCollectRemaining ? rem : 0;

      const res = await apiFetch('/api/sales/scan-to-deliver', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scan_code: orderNo, order_id: scannedOrder.id, amount_collected: collectAmt,
          account_id: accountId || 'ACC-101', payment_method: paymentMethod || 'نقد (كاش)', notes: 'تسليم فوري بالباركود (Scan to Deliver)'
        })
      }).then(r => r.json());

      if (res.success) {
        showToast(res.message || 'تم تسليم الطلب وترحيله بنجاح 👑🎉', 'success');
        setOrders && setOrders(orders.map(o => (o.id === scannedOrder.id || o.order_no === orderNo) ? {
          ...o, status: 'تم التسليم للعميل ✔️', production_status: 'DELIVERED',
          paid: (parseFloat(o.paid || 0) + collectAmt), remaining: Math.max(0, rem - collectAmt)
        } : o));
        window.dispatchEvent(new CustomEvent('erp:ordersChanged'));
        onSuccess && onSuccess();
      } else {
        showToast(res.error || 'فشلت عملية التسليم ❌', 'error');
      }
    } catch (e) {
      showToast('خطأ أثناء التسليم: ' + e.message, 'error');
    } finally {
      setScanDeliveryLoading(false);
    }
  };

  // ── حفظ تذكرة تعديل البروفة ──
  const handleSaveAlteration = async ({ payload, onSuccess }) => {
    setSubmittingAlteration(true);
    try {
      const res = await apiFetch('/api/alterations', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }).then(r => r.json());

      if (res.success) {
        showToast(res.message || 'تم قيد تذكرة تعديل البروفة بنجاح ✂️👗', 'success');
        window.dispatchEvent(new CustomEvent('erp:alterationChanged'));
        onSuccess && onSuccess();
      } else {
        showToast(res.error || 'فشل حفظ تذكرة التعديل ❌', 'error');
      }
    } catch (err) {
      showToast('خطأ: ' + err.message, 'error');
    } finally {
      setSubmittingAlteration(false);
    }
  };

  return {
    handleSaveInvoice, handleUpdateStatus, handleDelete, handleConfirmDelivery, submittingDelivery,
    handleConfirmScanDelivery, scanDeliveryLoading, handleSaveAlteration, submittingAlteration,
    isSubmittingPOS, setIsSubmittingPOS
  };
}

export default useOrderActions;
