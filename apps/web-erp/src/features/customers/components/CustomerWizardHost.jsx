// CustomerWizardHost.jsx — Unified 3-Step Add/Edit Customer Wizard & Print Hub Host
import React, { useState, useCallback, useMemo } from 'react';
import { PrintModal } from '../../../components/PrintModal.jsx';
import { CustomerModal } from './CustomerModal.jsx';
import { CustomerMeasurementsModal } from './CustomerMeasurementsModal.jsx';
import { CustomerHistoryModal } from './CustomerHistoryModal.jsx';

export function CustomerWizardHost({
  embedded = false, portalMeta = {}, inventory = [], onResetPortal,
  activeStep, setActiveStep, modalCustomer, setModalCustomer,
  customers = [], products = [], orders = [], currency = {},
  isSaving = false, showToast, getKnownPrincesses,
  handleSaveCustomer, handleSaveMeasurements, handleSaveLedger, onDeleteCustomer,
}) {
  const [selectedInvoice, setSelectedInvoice] = useState(null);
  const [selectedJobCard, setSelectedJobCard] = useState(null);

  const closeWizard = useCallback(() => {
    if (embedded && typeof onResetPortal === 'function') {
      onResetPortal();
      return;
    }
    setActiveStep(null);
    setModalCustomer(null);
  }, [embedded, onResetPortal, setActiveStep, setModalCustomer]);

  const onSaveCustomerModal = async (payload, proceedToMeasurements) => {
    if (proceedToMeasurements) {
      setModalCustomer((prev) => ({
        ...(prev || {}), ...payload, isDraftOrder: true, isNew: !payload.id && !payload.customer_id,
      }));
      setActiveStep(2);
      return payload;
    }
    const saved = await handleSaveCustomer(payload, { throwOnError: true });
    if (saved) { closeWizard(); return saved; }
    return false;
  };

  const onProceedToFinanceFromMeas = (enrichedMeas, savedCust) => {
    const measTotal = (enrichedMeas || []).reduce((sum, m) => sum + (parseFloat(m.adjusted_price) || 0), 0);
    const baseCust = savedCust || modalCustomer || {};
    const curTotal = parseFloat(baseCust.ledger?.total_sales || 0);
    const curSub = parseFloat(baseCust.ledger?.subtotal || 0);
    setModalCustomer({
      ...baseCust, measurements: enrichedMeas, isDraftOrder: true,
      ledger: {
        ...(baseCust.ledger || {}),
        base_price: measTotal > 0 ? measTotal : (baseCust.ledger?.base_price || 0),
        total_sales: curTotal > 0 ? curTotal : (measTotal > 0 ? measTotal : (baseCust.total_sales || 0)),
        subtotal: curSub > 0 ? curSub : (measTotal > 0 ? measTotal : (baseCust.total_sales || 0)),
      },
    });
    setActiveStep(3);
  };

  const onSaveLedgerAndSync = async (c, p, opt) => {
    const saved = await handleSaveLedger(c, p, opt);
    if (saved) {
      const confirmedOrderId = saved.order_id || saved.order_no || saved.latest_order_no || '';
      if (confirmedOrderId) {
        setModalCustomer({ ...saved, isNew: false, isDraftOrder: false, order_id: confirmedOrderId, latest_order_no: confirmedOrderId });
      } else {
        closeWizard();
      }
    }
    return saved;
  };

  const effectiveCustomer = modalCustomer || {
    customer_id: '', name: '', phone: '', measurements: [], isNew: true, isDraftOrder: true,
    ledger: { total_sales: 0, deposit: 0, total_paid: 0, remaining: 0 },
  };
  const baseCurrObj = (portalMeta?.currencies || []).find(c => c.is_base) || (portalMeta?.currencies || [])[0] || {};
  const matchedCurrObj = (portalMeta?.currencies || []).find(c => String(c.code || '').toUpperCase() === String(currency?.code || '').toUpperCase()) || baseCurrObj;
  const activeCurrSymbol = matchedCurrObj?.symbol || matchedCurrObj?.code || currency?.symbol || currency?.code || '';
  const sessionSummary = useMemo(() => {
    const c = effectiveCustomer || {};
    const firstM = (Array.isArray(c.measurements) && c.measurements[0]) || {};
    const leg = c.ledger || {};
    const net = parseFloat(leg.total_order_amount ?? leg.total_sales ?? c.total_sales ?? firstM.adjusted_price ?? 0) || 0;
    const paid = parseFloat(leg.deposit ?? leg.total_paid ?? c.deposit ?? 0) || 0;
    return {
      customerName: c.name || c.customer_name || '—',
      wearerName: firstM.child_name || c.child_name || '—',
      modelName: firstM.selected_model || firstM.model_name || '—',
      netAmount: net,
      paidAmount: paid,
      remainingAmount: Math.max(0, net - paid),
      currencySymbol: activeCurrSymbol,
    };
  }, [effectiveCustomer, activeCurrSymbol]);

  const printTarget = selectedInvoice || selectedJobCard;

  return (
    <React.Fragment>
      {activeStep === 1 && (
        <CustomerModal
          isOpen embedded={embedded} portalMeta={portalMeta} summaryData={sessionSummary} onClose={closeWizard} customer={modalCustomer} customers={customers}
          onSave={onSaveCustomerModal} isSaving={isSaving} showToast={showToast}
          onDeleteCustomer={onDeleteCustomer ? (c) => { closeWizard(); onDeleteCustomer(c); } : undefined}
          currentStep={1} onSwitchStep={setActiveStep}
        />
      )}
      {activeStep === 2 && (
        <CustomerMeasurementsModal
          isOpen embedded={embedded} portalMeta={portalMeta} summaryData={sessionSummary} inventory={inventory} onClose={closeWizard} customer={effectiveCustomer} products={products} currency={currency}
          onSaveMeasurements={handleSaveMeasurements} onProceedToFinance={onProceedToFinanceFromMeas}
          isSaving={isSaving} showToast={showToast} getKnownPrincesses={getKnownPrincesses}
          currentStep={2} onSwitchStep={setActiveStep}
        />
      )}
      {activeStep === 3 && (
        <CustomerHistoryModal
          isOpen embedded={embedded} portalMeta={portalMeta} summaryData={sessionSummary} onClose={closeWizard} customer={effectiveCustomer} orders={orders} currency={currency}
          onSaveLedger={onSaveLedgerAndSync} isSaving={isSaving} showToast={showToast}
          onPrintInvoice={setSelectedInvoice} onPrintJobCard={setSelectedJobCard}
          currentStep={3} onSwitchStep={setActiveStep}
        />
      )}
      {printTarget && typeof PrintModal !== 'undefined' && (
        <PrintModal
          isOpen onClose={() => { setSelectedInvoice(null); setSelectedJobCard(null); }}
          customer={printTarget} defaultTemplate={selectedJobCard ? 'job_ticket' : 'thermal'} products={products}
          order={{
            order_no: printTarget.order_id || printTarget.order_no || printTarget.latest_order_no || '',
            production_order_no: printTarget.production_order_no || printTarget.production_orders?.[0] || '',
            customer_name: printTarget.name, phone: printTarget.phone,
            child_name: printTarget.measurements?.[0]?.child_name || '',
            total: parseFloat(printTarget.ledger?.total_sales || printTarget.total_sales || 0),
            paid: parseFloat(printTarget.ledger?.deposit || printTarget.ledger?.total_paid || printTarget.deposit || 0),
            remaining: parseFloat(printTarget.ledger?.remaining ?? printTarget.remaining ?? 0),
            currency: currency?.display || activeCurrSymbol, delivery_date: printTarget.measurements?.[0]?.event_date || '',
            items: (printTarget.measurements || []).map((m, idx) => ({
              id: m.id || idx, name: m.model_name || m.selected_model || '',
              product_name: m.model_name || m.selected_model || '', qty: 1,
              price: parseFloat(m.adjusted_price || printTarget.ledger?.total_sales || 0),
              total_price: parseFloat(m.adjusted_price || printTarget.ledger?.total_sales || 0),
            })),
          }}
          measurements={printTarget.measurements?.[0] || {}}
          product={products?.find((p) => p.name === (printTarget.measurements?.[0]?.model_name || printTarget.measurements?.[0]?.selected_model))}
        />
      )}
    </React.Fragment>
  );
}

if (typeof window !== 'undefined') {
  window.CustomerWizardHost = CustomerWizardHost;
}

export default CustomerWizardHost;
