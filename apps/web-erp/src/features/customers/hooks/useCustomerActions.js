import { apiFetch } from '../../../services/api/apiClient.js';
import { useState, useCallback } from 'react';
import { BrandService } from '../../../services/brandService.js';

// src/features/customers/hooks/useCustomerActions.js
export function useCustomerActions({
  customers = [], setCustomers, orders = [], showToast, currency = {}, onSendToFactory
}) {
  const [isSaving, setIsSaving] = useState(false);

  const handleSaveCustomer = useCallback(async (payload, options = {}) => {
    if (!payload.name || !payload.name.trim()) {
      showToast && showToast('اسم العميل مطلوب', 'error');
      return false;
    }
    if (!payload.phone || !payload.phone.trim()) {
      showToast && showToast('رقم الهاتف مطلوب', 'error');
      return false;
    }
    setIsSaving(true);
    const custId = payload.customer_id || payload.id;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 90000);

    try {
      const idemKey = `cust-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const res = await apiFetch('/api/crm/customers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idemKey },
        body: JSON.stringify(payload),
        signal: controller.signal
      });
      const apiRes = await res.json().catch(() => ({}));
      if (!res.ok || apiRes.success === false) {
        throw new Error(apiRes.error || apiRes.message || 'فشل حفظ بيانات العميل في السيرفر');
      }

      const rawRec = (apiRes && (apiRes.data || apiRes.customer)) || {};
      const existingCust = (customers || []).find(c => String(c.customer_id || c.id) === String(custId) || (payload.phone && String(c.phone).trim() === String(payload.phone).trim()));
      const newRecord = {
        ...(existingCust || {}), ...payload, ...rawRec,
        customer_id: apiRes.customer_id || rawRec.customer_id || rawRec.id || custId,
        id: apiRes.customer_id || rawRec.id || rawRec.customer_id || custId,
        order_id: apiRes.order_id || rawRec.order_id || rawRec.latest_order_no || null,
        order_no: apiRes.order_no || rawRec.order_no || rawRec.latest_order_no || null,
        production_order_id: apiRes.production_order_id || rawRec.production_order_id || rawRec.production_order_no || null,
        production_order_no: apiRes.production_order_no || rawRec.production_order_no || null,
        production_orders: apiRes.production_orders || rawRec.production_orders || [],
        voucher_id: apiRes.voucher_id || rawRec.voucher_id || null,
        voucher_no: apiRes.voucher_no || rawRec.voucher_no || rawRec.latest_voucher_no || null,
        receipt_voucher: apiRes.receipt_voucher || rawRec.receipt_voucher || null,
        measurements: (rawRec.measurements?.length ? rawRec.measurements : (payload.measurements?.length ? payload.measurements : (existingCust?.measurements || []))),
        children: (rawRec.children?.length ? rawRec.children : (payload.children?.length ? payload.children : (existingCust?.children || [])))
      };
      const finalCustId = newRecord.id || newRecord.customer_id || custId;

      if (typeof setCustomers === 'function') {
        setCustomers(prev => [newRecord, ...(prev || []).filter(c => {
          const cid = c.customer_id || c.id;
          return cid !== finalCustId && cid !== custId && (!payload.phone?.trim() || c.phone !== payload.phone.trim());
        })]);
      }
      window.dispatchEvent(new CustomEvent('erp:customersChanged'));
      if (payload.confirm_order || newRecord.order_id || newRecord.order_no || newRecord.voucher_id) {
        window.dispatchEvent(new CustomEvent('erp:ordersChanged'));
        window.dispatchEvent(new CustomEvent('erp:financialsChanged'));
      }
      const depAmt = parseFloat(payload.ledger?.deposit || payload.deposit || 0);
      const vNo = options?.voucherNo || newRecord.voucher_no || payload.ledger?.latest_voucher_no || '';
      const cName = payload.name || payload.customer_name || 'العميل';
      const currSym = currency?.symbol || currency?.code || (currency?.display ? currency.display.split(' ')[0] : '');
      const successMsg = (depAmt > 0 && vNo)
        ? `تم حفظ بيانات ${cName} واعتماد سند القبض (${vNo})`
        : (depAmt > 0 ? `تم حفظ بيانات ${cName} وقيد دفعة (${depAmt.toLocaleString('en-US')} ${currSym})` : `تم حفظ بيانات ${cName} بنجاح`);
      if (!options?.silent) showToast && showToast(successMsg, 'success');
      return newRecord;
    } catch (err) {
      const errMsg = err?.name === 'AbortError'
        ? 'انتهت مهلة انتظار السيرفر (90 ثانية) — يرجى مراجعة الجدول قبل إعادة الإرسال'
        : (err.message || 'فشل حفظ بيانات العميل في السيرفر');
      showToast && showToast(errMsg, 'error');
      if (options?.throwOnError) throw err;
      return false;
    } finally {
      clearTimeout(timeoutId);
      setIsSaving(false);
    }
  }, [customers, setCustomers, showToast, currency]);

  const handleSaveMeasurements = useCallback(async (targetCust, newMeasurements, options = {}) => {
    if (!targetCust) return false;
    return await handleSaveCustomer({ ...targetCust, measurements: newMeasurements, confirm_order: false, save_mode: 'measurements_only' }, options);
  }, [handleSaveCustomer]);

  const handleSaveLedger = useCallback(async (targetCust, newLedger, options = {}) => {
    if (!targetCust) return false;
    const shouldConfirm = options?.confirmOrder || newLedger?.confirm_order || targetCust?.isDraftOrder;
    const updatedCustomer = {
      ...targetCust, ledger: newLedger, confirm_order: Boolean(shouldConfirm),
      delivery_date: newLedger.delivery_date || targetCust.delivery_date, event_date: newLedger.event_date || targetCust.event_date,
      child_id: newLedger.child_id || targetCust.child_id, child_name: newLedger.child_name || targetCust.child_name,
      total_sales: newLedger.total_sales, subtotal: newLedger.subtotal !== undefined ? newLedger.subtotal : newLedger.total_sales,
      total_paid: newLedger.total_paid, deposit: newLedger.deposit,
      delivery_fee: newLedger.delivery_fee !== undefined ? newLedger.delivery_fee : newLedger.delivery,
      delivery_payment_mode: newLedger.delivery_payment_mode, remaining: newLedger.remaining
    };
    return await handleSaveCustomer(updatedCustomer, { throwOnError: true, ...options });
  }, [handleSaveCustomer]);

  const handleDeleteCustomer = useCallback(async (customerId, skipConfirm = false) => {
    if (!skipConfirm && !window.confirm('هل أنت متأكد من رغبتك في حذف هذا العميل؟')) return false;
    try {
      const res = await apiFetch('/api/customers/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ customer_id: customerId, id: customerId })
      });
      const d = await res.json();
      if (!res.ok || d.success === false) throw new Error(d.error || d.message || 'فشل حذف سجل العميل');
      if (typeof setCustomers === 'function') setCustomers(prev => (prev || []).filter(c => (c.customer_id || c.id) !== customerId));
      window.dispatchEvent(new CustomEvent('erp:customersChanged'));
      showToast && showToast('تم حذف سجل العميل بنجاح', 'info');
      return true;
    } catch (e) {
      showToast && showToast(e.message || 'تعذر حذف العميل من السيرفر', 'error');
      return false;
    }
  }, [setCustomers, showToast]);

  const findCustomerOrder = (c) => {
    const cId = String(c.id || c.customer_id || ''), cName = String(c.name || c.customer_name || '').trim();
    return (orders || []).find(o => (o.customer_id && String(o.customer_id) === cId) || (o.customer_name && String(o.customer_name).trim() === cName));
  };

  const handleOpenDressCard = useCallback((c) => {
    const custOrder = findCustomerOrder(c);
    const orderNo = custOrder?.order_no || c.order_no || (c.latest_order_no && !String(c.latest_order_no).startsWith('INV-') ? c.latest_order_no : '') || c.customer_id || c.id;
    if (!orderNo) return showToast && showToast('لا يوجد طلب معتمد لفتح كرت الفستان', 'error');
    window.open(`/dress_card.html?order=${encodeURIComponent(orderNo)}`, '_blank');
  }, [orders, showToast]);

  const handleSendWhatsAppDressCard = useCallback((c) => {
    const custOrder = findCustomerOrder(c);
    const orderNo = custOrder?.order_no || c.order_no || c.customer_id || c.id || '';
    const origin = (typeof window !== 'undefined' && window.location) ? window.location.origin : '';
    const dressCardUrl = `${origin}/dress_card.html?order=${encodeURIComponent(orderNo)}`;
    const trackingUrl = `${origin}/track.html?order=${encodeURIComponent(orderNo)}`;
    const childName = custOrder?.child_name || c.measurements?.[0]?.child_name || c.children?.[0]?.child_name || '—';
    const model = custOrder?.product_name || c.measurements?.[0]?.model_name || c.measurements?.[0]?.selected_model || '—';
    const rem = custOrder?.remaining ?? c.ledger?.remaining ?? 0;
    const brandName = (typeof window !== 'undefined' && BrandService) ? BrandService.getProfile().name : '';
    const currDisp = currency?.display || currency?.code || '';
    const msg = `👑 *${brandName}* 👑\nأهلاً وسهلاً *${c.name || c.customer_name || ''}*\nوثيقة الحجز وكرت الفستان للمستفيدة *${childName}*\n\nالموديل: ${model}\nرقم الطلب: ${orderNo}\nالمتبقي: ${rem} ${currDisp}\n\nكرت الفستان:\n${dressCardUrl}\n\nتتبع الطلب:\n${trackingUrl}`;
    let phone = c.phone ? String(c.phone).replace(/\D/g, '') : '';
    if (phone.startsWith('0')) phone = '967' + phone.substring(1);
    else if (!phone.startsWith('967') && !phone.startsWith('966') && phone.length > 0) phone = '967' + phone;
    window.open(phone ? `https://wa.me/${phone}?text=${encodeURIComponent(msg)}` : `https://wa.me/?text=${encodeURIComponent(msg)}`, '_blank');
  }, [orders, currency]);

  const handleDispatchToFactory = useCallback((c) => {
    if (typeof onSendToFactory !== 'function') return;
    const latestMeas = (c.measurements && c.measurements.length > 0) ? c.measurements[0] : null;
    const cid = c.customer_id || c.id || '';
    const mPrice = parseFloat(latestMeas?.adjusted_price || latestMeas?.price || 0);
    const totS = mPrice > 0 ? mPrice : parseFloat(c.ledger?.total_sales ?? c.total_sales ?? 0);
    const prodName = latestMeas?.selected_model || latestMeas?.model_name || '';
    onSendToFactory({
      customer_id: cid, order_no: c.order_no || '', customer: c.name || c.customer_name, customer_name: c.name || c.customer_name,
      child_name: latestMeas?.child_name || c.children?.[0]?.child_name || '',
      product: prodName, product_name: prodName, measurements: latestMeas, quantity: 1,
      total_amount: totS, paid_amount: 0, remaining_amount: totS, currency: currency?.display || currency?.code || '',
      notes: `أمر تفصيل للعميل: ${c.name || ''}`
    });
  }, [onSendToFactory, currency]);

  return {
    isSaving, handleSaveCustomer, handleSaveMeasurements,
    handleSaveLedger, handleDeleteCustomer, handleOpenDressCard,
    handleSendWhatsAppDressCard, handleDispatchToFactory
  };
}

export default useCustomerActions;
