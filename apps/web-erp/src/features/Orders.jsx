import { apiFetch } from '../services/api/apiClient.js';
import React, { useState, useCallback } from 'react';
import { PrintModal } from '../components/PrintModal.jsx';
import { getLocalTodayIso } from '../config/constants.js';
import { ShippingCodWorkspace } from './eco1/ShippingCodWorkspace.jsx';
import {
  OrdersHeader as HeaderComp, OrdersFilterBar as FilterBarComp, OrdersTable as TableComp,
  OrderFormModal as FormModalComp, OrdersPosStudio as PosStudioComp, OrderDeliveryModal as DeliveryModalComp,
  OrderScanDeliverModal as ScanDeliverModalComp, OrderAlterationModal as AlterationModalComp,
  OrderCustomerMessageModal as MessageModalComp, OrderQuoteModal as QuoteModalComp,
  OrderDetailModal as DetailModalComp, ReadyOrdersPanel as ReadyOrdersComp,
} from './orders/components/index.js';
import { useOrderActions } from './orders/hooks/useOrderActions.js';
import { useOrdersData } from './orders/hooks/useOrdersData.js';
import { usePosReturnAction } from './orders/hooks/usePosReturnAction.js';
import { getCustomerName, orderUtils } from './orders/utils/orderUtils.js';
import { salesAPI } from '../services/api/ordersApi.js';
import { CurrencyService } from '../services/currencyService.js';
import AppModal from '../components/ui/AppModal';

// src/features/Orders.jsx
export function Orders({ currentUser, orders = [], setOrders, customers = [], products = [], campaigns = [], showToast, currency }) {
  const [activeMode, setActiveMode] = useState('pos');
  const [cart, setCart] = useState([]);
  const [isEditing, setIsEditing] = useState(false);
  const [editingOrderId, setEditingOrderId] = useState(null);
  const [editingOrder, setEditingOrder] = useState(null);
  const [showFormModal, setShowFormModal] = useState(false);

  const [selectedOrderDetail, setSelectedOrderDetail] = useState(null);
  const [deliveryModalOrder, setDeliveryModalOrder] = useState(null);
  const [scanDeliverModalOpen, setScanDeliverModalOpen] = useState(false);
  const [alterationModalOrder, setAlterationModalOrder] = useState(null);
  const [customerMessageModalData, setCustomerMessageModalData] = useState(null);
  const [printModalData, setPrintModalData] = useState(null);
  const [printTemplate, setPrintTemplate] = useState('thermal');
  const [showQuoteModal, setShowQuoteModal] = useState(false);
  const [quoteText, setQuoteText] = useState('');

  const useData = useOrdersData || (() => ({ filteredOrders: orders, stats: {} }));
  const useActions = useOrderActions || (() => ({}));

  const { search, setSearch, statusFilter, setStatusFilter, deliveryDateFilter, setDeliveryDateFilter, filteredOrders, stats, currencyDisplay } = useData({ orders, setOrders, currency });

  const openCustomerMessageModal = useCallback((ord) => {
    if (orderUtils?.buildRoyalCustomerConfirmation) {
      const data = orderUtils.buildRoyalCustomerConfirmation(ord, customers, products, currencyDisplay);
      setCustomerMessageModalData(data);
    }
  }, [customers, products, currencyDisplay]);

  const {
    handleSaveInvoice, handleUpdateStatus, handleDelete,
    handleConfirmDelivery, submittingDelivery,
    handleConfirmScanDelivery, scanDeliveryLoading,
    handleSaveAlteration, submittingAlteration,
    isSubmittingPOS, setIsSubmittingPOS
  } = useActions({ orders, setOrders, showToast, currencyDisplay, openCustomerMessageModal });
  const { handleReturnPosOrder, returningOrderId } = (usePosReturnAction || (() => ({})))({ setOrders, showToast });

  const handleEdit = (ord) => {
    setEditingOrder(ord);
    setEditingOrderId(ord.id);
    setIsEditing(true);
    setShowFormModal(true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCancelEdit = () => {
    setIsEditing(false);
    setEditingOrderId(null);
    setEditingOrder(null);
    setShowFormModal(false);
  };

  const handleOpenQuote = async (modelName) => {
    if (!modelName) return showToast && showToast('يرجى اختيار الصنف أولاً', 'error');
    try {
      const res = await apiFetch(`/api/pricing/quick-quote?model_name=${encodeURIComponent(modelName)}`).then(r => r.json());
      if (res.success) { setQuoteText(res.quote_text); setShowQuoteModal(true); }
    } catch { showToast && showToast('تعذر جلب عرض السعر', 'error'); }
  };

  const openPrintModal = (ord, template = 'thermal') => {
    const cust = (customers || []).find(c => getCustomerName ? getCustomerName(c) === ord.customer_name : c.name === ord.customer_name);
    const childMeas = cust?.measurements?.find(m => m.child_name === ord.child_name) || cust?.measurements?.[0];
    const tot = parseFloat(ord.total ?? ord.total_amount ?? 0), pd = parseFloat(ord.paid ?? ord.paid_amount ?? 0);
    const prod = (products || []).find(p => (ord.product_id && (p.id === ord.product_id || p.product_id === ord.product_id)) || p.name === ord.product_name);
    setPrintTemplate(template);
    setPrintModalData({
      order: { ...ord, total: tot, paid: pd, remaining: Math.max(0, tot - pd), child_name: ord.child_name || childMeas?.child_name || 'الأميرة', product_name: ord.product_name || 'موديل راقي', qty: ord.qty ?? ord.quantity ?? 1 },
      customer: cust, measurements: childMeas, product: prod, products
    });
  };

  const handlePOSCheckout = async (posParams) => {
    setIsSubmittingPOS(true);
    try {
      const ordCurr = CurrencyService.normalizeCode(currencyDisplay || CurrencyService.getActiveCurrencyCode());
      const ordRate = CurrencyService ? CurrencyService.getRate(ordCurr) : 1.0;
      const rawPaid = posParams.posCashReceived !== '' ? Math.max(0, Math.min(parseFloat(posParams.posCashReceived) || 0, posParams.posNetTotal)) : 0;
      let actualPaid = posParams.posPaymentMethod === 'آجل / جزئي' ? rawPaid : posParams.posNetTotal;
      const selCust = (customers || []).find(c => (c.customer_id || c.id) === posParams.posCustomerId || (getCustomerName ? getCustomerName(c) : c.name) === posParams.posCustomerName);
      const resolvedCustId = posParams.posCustomerId || selCust?.customer_id || selCust?.id || 'CUST-GENERAL';
      if (posParams.posPaymentMethod === 'آجل / جزئي' && (!resolvedCustId || resolvedCustId === 'CUST-GENERAL')) {
        showToast && showToast('يرجى اختيار عميل مسجل (غير عميل عام) لإتمام البيع الآجل أو الجزئي ⚠️', 'error');
        return;
      }
      const selChld = selCust?.measurements?.find(m => m.child_name === posParams.posChildName);
      const posPayload = {
        id: '', order_no: '', customer_id: resolvedCustId,
        customer_name: posParams.posCustomerName, child_id: selChld?.child_id || selChld?.id || null, child_name: posParams.posChildName || 'الأميرة',
        product_name: posParams.cart.length === 1 ? posParams.cart[0].product_name : `سلة كاشير (${posParams.cart.length} أصناف)`,
        qty: posParams.cart.reduce((s, i) => s + (i.qty || 1), 0), subtotal: posParams.posSubtotal, discount: posParams.posDiscountNum, tax: posParams.posTaxTotal || 0,
        gift_wrap: !!posParams.posGiftWrap, gift_wrap_fee: posParams.posGiftWrapFee || 0,
        split_payment_details: posParams.splitDetails || null,
        cash_account_id: posParams.cashAccountId || undefined, bank_account_id: posParams.bankAccountId || undefined,
        total_amount: posParams.posNetTotal, total: posParams.posNetTotal, paid_amount: actualPaid, paid: actualPaid,
        remaining: Math.max(0, posParams.posNetTotal - actualPaid), payment_method: posParams.posPaymentMethod, currency: ordCurr, exchange_rate: ordRate,
        order_type: 'pos', is_pos: true, order_date: getLocalTodayIso(), delivery_date: getLocalTodayIso(), status: 'جاهز للتسليم 🛍️', production_status: 'جاهز للتسليم 🛍️',
        items: posParams.cart.map(i => ({
          product_id: i.product_id, variant_id: i.variant_id || null,
          product_name: i.product_name, age_size: i.age_size || '', color_name: i.color_name || '',
          sku: i.sku || '', barcode: i.barcode || '',
          quantity: i.qty, unit_price: i.unit_price, total_price: i.total_price,
          selected_color: i.color_name || i.selected_color || i.color || '', tax_category: i.tax_category || 'EXEMPT'
        }))
      };
      let res = null;
      if (salesAPI?.createOrder) res = await salesAPI.createOrder(posPayload);
      else {
        const fetchRes = await apiFetch('/api/sales/orders', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(posPayload) });
        res = await fetchRes.json().catch(() => ({}));
      }
      if (res && res.error) throw new Error(res.error);
      const savedOrd = (res && (res.data || res.order)) || {};
      const officialOrd = { ...posPayload, ...savedOrd, order_no: savedOrd.order_no || posPayload.order_no, id: savedOrd.id || posPayload.id };
      setOrders && setOrders(prev => [officialOrd, ...(prev || []).filter(o => o.id !== posPayload.id && o.order_no !== posPayload.order_no)]);
      showToast && showToast(`تم إتمام عملية البيع وإصدار الفاتورة (${officialOrd.order_no}) سحابياً ⚡🧾`);
      window.dispatchEvent(new CustomEvent('erp:inventoryChanged'));
      openCustomerMessageModal(officialOrd);
      posParams.clearCart();
    } catch (err) { showToast && showToast(err.message || 'خطأ في البيع', 'error'); }
    finally { setIsSubmittingPOS(false); }
  };

  return (
    <div className={`animate-fadeIn text-right ${activeMode === 'pos' ? 'h-full flex flex-col overflow-hidden' : 'h-full flex flex-col px-3 md:px-5 py-2.5 space-y-2.5 overflow-y-auto custom-scrollbar'}`} dir="rtl">
      {activeMode === 'pos' && PosStudioComp && (
        <PosStudioComp
          products={products} orders={orders} customers={customers} currencyDisplay={currencyDisplay}
          cart={cart} setCart={setCart} onCheckout={handlePOSCheckout} isSubmittingPOS={isSubmittingPOS}
          showToast={showToast} activeMode={activeMode} setActiveMode={setActiveMode}
          ordersCount={orders.length} onOpenScanDeliver={() => setScanDeliverModalOpen(true)} stats={stats}
          onOpenNewOrder={() => { handleCancelEdit(); setShowFormModal(true); }}
        />
      )}

      {activeMode !== 'pos' && (
        <div className="space-y-2.5">
          {HeaderComp && (
            <HeaderComp
              activeMode={activeMode}
              setActiveMode={setActiveMode}
              cartCount={cart.reduce((s, i) => s + (i.qty || 1), 0)}
              ordersCount={orders.length}
              onOpenScanDeliver={() => setScanDeliverModalOpen(true)}
              isEditing={isEditing}
              onCancelEdit={handleCancelEdit}
              onOpenNewOrder={() => { handleCancelEdit(); setShowFormModal(true); }}
              stats={stats}
              currencyDisplay={currencyDisplay}
            />
          )}
          {activeMode === 'shipping' ? (
            <ShippingCodWorkspace orders={orders} currentUser={currentUser} showToast={showToast} />
          ) : (
          <div className="lp-crm-portal-card bg-white dark:bg-slate-900 rounded-[24px] border border-slate-200 dark:border-slate-800 p-4 space-y-3 shadow-2xs">
            {FilterBarComp && (
              <FilterBarComp
                search={search} setSearch={setSearch}
                statusFilter={statusFilter} setStatusFilter={setStatusFilter}
                deliveryDateFilter={deliveryDateFilter} setDeliveryDateFilter={setDeliveryDateFilter}
                count={filteredOrders.length} stats={stats}
              />
            )}
            {TableComp && (
              <TableComp
                orders={filteredOrders} customers={customers} currencyDisplay={currencyDisplay}
                handleUpdateStatus={handleUpdateStatus} handleEdit={handleEdit} handleDelete={handleDelete}
                onOpenDeliveryModal={setDeliveryModalOrder} onOpenCustomerMessage={openCustomerMessageModal}
                onOpenPrintModal={openPrintModal} onOpenAlterationModal={setAlterationModalOrder}
                onViewOrderDetail={setSelectedOrderDetail} onReturnPosOrder={handleReturnPosOrder}
                returningOrderId={returningOrderId}
              />
            )}
          </div>
          )}
        </div>
      )}
      {(showFormModal || isEditing) && FormModalComp && (
        <AppModal onClose={handleCancelEdit} variant="bare" backdropClassName="bg-black/60 backdrop-blur-xs items-start pt-16 pb-4 px-4 overflow-hidden erp-modal-backdrop">
          <div className="w-full max-w-4xl mx-auto erp-modal-enter">
            <FormModalComp isOpen={showFormModal || isEditing} onClose={handleCancelEdit} isEditing={isEditing} editingOrderId={editingOrderId} editingOrder={editingOrder} customers={customers} products={products} campaigns={campaigns} currencyDisplay={currencyDisplay} onSaveInvoice={handleSaveInvoice} onOpenQuote={handleOpenQuote} />
          </div>
        </AppModal>
      )}
      {DetailModalComp && selectedOrderDetail && <DetailModalComp order={selectedOrderDetail} onClose={() => setSelectedOrderDetail(null)} customers={customers} currencyDisplay={currencyDisplay} onOpenDelivery={setDeliveryModalOrder} onOpenCustomerMessage={openCustomerMessageModal} onOpenPrint={openPrintModal} onOpenAlteration={setAlterationModalOrder} onReturnPosOrder={handleReturnPosOrder} showToast={showToast} />}
      {DeliveryModalComp && deliveryModalOrder && <DeliveryModalComp order={deliveryModalOrder} onClose={() => setDeliveryModalOrder(null)} customers={customers} currencyDisplay={currencyDisplay} onConfirmDelivery={handleConfirmDelivery} submittingDelivery={submittingDelivery} onPrintInvoice={(ord) => { setDeliveryModalOrder(null); openPrintModal(ord, 'thermal'); }} />}
      {ScanDeliverModalComp && scanDeliverModalOpen && <ScanDeliverModalComp isOpen={scanDeliverModalOpen} onClose={() => setScanDeliverModalOpen(false)} orders={orders} currencyDisplay={currencyDisplay} onConfirmScanDelivery={handleConfirmScanDelivery} scanDeliveryLoading={scanDeliveryLoading} showToast={showToast} />}
      {AlterationModalComp && alterationModalOrder && <AlterationModalComp order={alterationModalOrder} onClose={() => setAlterationModalOrder(null)} onSaveAlteration={handleSaveAlteration} submittingAlteration={submittingAlteration} />}
      {MessageModalComp && customerMessageModalData && <MessageModalComp data={customerMessageModalData} onClose={() => setCustomerMessageModalData(null)} showToast={showToast} />}
      {QuoteModalComp && showQuoteModal && <QuoteModalComp isOpen={showQuoteModal} onClose={() => setShowQuoteModal(false)} quoteText={quoteText} showToast={showToast} />}
      {printModalData && typeof PrintModal !== 'undefined' && <PrintModal isOpen={!!printModalData} order={printModalData.order} customer={printModalData.customer} measurements={printModalData.measurements} product={printModalData.product} products={printModalData.products} defaultTemplate={printTemplate} onClose={() => setPrintModalData(null)} />}
    </div>
  );
}

export default Orders;
