import { apiFetch } from '../services/api/apiClient.js';
import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { PrintModal } from '../components/PrintModal.jsx';
import { canCreateCustomer } from '../config/rbac.js';
import { CustomersHeader as HeaderComp } from './customers/components/CustomersHeader.jsx';
import { CustomersFilterBar as FilterBarComp } from './customers/components/CustomersFilterBar.jsx';
import { CustomerTable as TableComp } from './customers/components/CustomerTable.jsx';
import { CustomerWizardHost } from './customers/components/CustomerWizardHost.jsx';
import { CustomerDeleteConfirmModal as DeleteConfirmComp } from './customers/components/CustomerDeleteConfirmModal.jsx';
import { useCustomerActions } from './customers/hooks/useCustomerActions.js';
import { useCustomersData } from './customers/hooks/useCustomersData.js';
import { useCustomerPortalMeta } from './customers/hooks/useCustomerPortalMeta.js';
// src/features/Customers.jsx - المنسق الرئيسي لقسم العملاء والبوابة المركزية المضمّنة
export function Customers({
  customers = [], setCustomers, products = [], orders = [], inventory = [],
  currentUser = null, showToast, currency = {}, onSendToFactory
}) {
  const canCreate = canCreateCustomer(currentUser);
  const crmCustomers = useMemo(() => (Array.isArray(customers) ? customers.filter((c) => String(c?.customer_id || c?.id || '') !== 'CUST-GENERAL') : []), [customers]);
  const [viewMode, setViewMode] = useState(() => (canCreate ? 'portal' : 'registry'));
  const [activeStep, setActiveStep] = useState(1);
  const [modalCustomer, setModalCustomer] = useState(() => ({ isDraftOrder: true, isNew: true }));
  const [selectedInvoice, setSelectedInvoice] = useState(null);
  const [selectedJobCard, setSelectedJobCard] = useState(null);
  const [selectedPrintCustomer, setSelectedPrintCustomer] = useState(null);
  const [customerToDelete, setCustomerToDelete] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const { portalMeta } = useCustomerPortalMeta();

  const useData = useCustomersData || (() => ({ filteredCustomers: customers, kpiStats: {} }));
  const useActions = useCustomerActions || (() => ({}));
  const {
    search, setSearch, categoryFilter, setCategoryFilter, kpiFilter, applyKpiFilter, kpiStats,
    sortBy, setSortBy, filteredCustomers, getKnownPrincesses, effectiveOrders
  } = useData({ customers: crmCustomers, setCustomers, orders, currency });
  const {
    isSaving, handleSaveCustomer, handleSaveMeasurements, handleSaveLedger,
    handleDeleteCustomer, handleOpenDressCard, handleSendWhatsAppDressCard, handleDispatchToFactory
  } = useActions({ customers, setCustomers, orders: effectiveOrders || orders, products, showToast, currency, onSendToFactory });

  const handleSelectKpiFilter = useCallback((filterKey) => {
    applyKpiFilter && applyKpiFilter(filterKey);
    setViewMode('registry');
  }, [applyKpiFilter]);

  const openAddCustomer = useCallback(() => {
    if (!canCreate) { setViewMode('registry'); return; }
    setModalCustomer({ isDraftOrder: true, isNew: true });
    setActiveStep(1);
    setViewMode('portal');
  }, [canCreate]);

  const openCustomerInPortal = useCallback((c, step = 1) => {
    if (!c) return;
    setModalCustomer({ ...c, isNew: false, isDraftOrder: false });
    setActiveStep(step);
    setViewMode('portal');
    const cid = c.customer_id || c.id;
    if (cid && !String(cid).startsWith('CUST-NEW')) {
      apiFetch(`/api/crm/customers/${encodeURIComponent(cid)}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((res) => {
          const live = res?.data || res?.customer;
          if (live && (live.id || live.customer_id)) {
            setModalCustomer({ ...live, isNew: false, isDraftOrder: false });
          }
        })
        .catch(() => {});
    }
  }, []);

  useEffect(() => {
    if (!canCreate && viewMode === 'portal' && modalCustomer?.isNew) setViewMode('registry');
  }, [canCreate, viewMode, modalCustomer?.isNew]);

  useEffect(() => {
    const onOpenCreate = () => openAddCustomer();
    window.addEventListener('erp:openCustomerPortalCreate', onOpenCreate);
    return () => window.removeEventListener('erp:openCustomerPortalCreate', onOpenCreate);
  }, [openAddCustomer]);

  const handleResetPortal = useCallback(() => {
    setModalCustomer({ isDraftOrder: true, isNew: true });
    setActiveStep(1);
    setViewMode('registry');
  }, []);

  return (
    <div className="space-y-1.5 animate-fadeIn text-right" dir="rtl">
      {HeaderComp && (
        <HeaderComp
          kpiStats={kpiStats}
          kpiFilter={kpiFilter}
          onSelectKpiFilter={handleSelectKpiFilter}
          viewMode={viewMode}
          setViewMode={setViewMode}
          canCreate={canCreate}
          onOpenAddCustomer={openAddCustomer}
          currency={currency}
        />
      )}
      {viewMode === 'portal' ? (
        <CustomerWizardHost
          embedded
          portalMeta={portalMeta}
          inventory={inventory}
          onResetPortal={handleResetPortal}
          activeStep={activeStep || 1}
          setActiveStep={setActiveStep}
          modalCustomer={modalCustomer}
          setModalCustomer={setModalCustomer}
          customers={customers}
          products={products}
          orders={effectiveOrders || orders}
          currency={currency}
          isSaving={isSaving}
          showToast={showToast}
          getKnownPrincesses={getKnownPrincesses}
          handleSaveCustomer={handleSaveCustomer}
          handleSaveMeasurements={handleSaveMeasurements}
          handleSaveLedger={handleSaveLedger}
          onDeleteCustomer={(c) => setCustomerToDelete(c)}
        />
      ) : (
        <React.Fragment>
          {FilterBarComp && (
            <FilterBarComp
              search={search} setSearch={setSearch}
              categoryFilter={categoryFilter} setCategoryFilter={setCategoryFilter}
              kpiFilter={kpiFilter} onClearKpiFilter={() => applyKpiFilter && applyKpiFilter('all')}
              portalMeta={portalMeta}
              sortBy={sortBy} setSortBy={setSortBy}
              filteredCount={filteredCustomers.length} totalCount={crmCustomers.length}
            />
          )}
          {TableComp && (
            <TableComp
              customers={filteredCustomers} totalCount={crmCustomers.length} orders={effectiveOrders || orders} currency={currency}
              onOpenAddCustomer={openAddCustomer}
              onClearFilters={() => { setSearch(''); applyKpiFilter && applyKpiFilter('all'); }}
              onEditCustomer={(c) => openCustomerInPortal(c, 1)}
              onOpenMeasurements={(c) => openCustomerInPortal(c, 2)}
              onOpenHistory={(c) => openCustomerInPortal(c, 3)}
              onSendToFactory={handleDispatchToFactory}
              onPrintInvoice={setSelectedInvoice}
              onPrintJobCard={setSelectedJobCard}
              onPrintUnified={setSelectedPrintCustomer}
              onOpenDressCard={handleOpenDressCard}
              onSendWhatsApp={handleSendWhatsAppDressCard}
              onDeleteCustomer={(c) => setCustomerToDelete(c)}
            />
          )}
        </React.Fragment>
      )}
      {/* مركز الطباعة الموحد (Unified Print Hub) */}
      {(selectedPrintCustomer || selectedInvoice || selectedJobCard) && typeof PrintModal !== 'undefined' && (() => {
        const target = selectedPrintCustomer || selectedInvoice || selectedJobCard;
        const defaultT = selectedJobCard ? 'job_ticket' : 'thermal';
        return (
          <PrintModal
            isOpen={true}
            onClose={() => { setSelectedPrintCustomer(null); setSelectedInvoice(null); setSelectedJobCard(null); }}
            customer={target}
            defaultTemplate={defaultT}
            products={products}
            order={{
              order_no: (target.latest_order_no && !String(target.latest_order_no).startsWith('INV-')) ? target.latest_order_no : (target.order_no || target.order_id || ''),
              customer_name: target.name, phone: target.phone,
              child_name: target.measurements?.[0]?.child_name || '',
              total: parseFloat(target.ledger?.total_sales || target.total_sales || 0),
              paid: parseFloat(target.ledger?.deposit || target.ledger?.total_paid || target.deposit || 0),
              remaining: parseFloat(target.ledger?.remaining ?? target.remaining ?? 0),
              currency: currency?.display || currency?.symbol || currency?.code || '', delivery_date: target.measurements?.[0]?.event_date || '',
              items: (target.measurements || []).map((m, idx) => ({ id: m.id || idx, name: m.model_name || m.selected_model || '', product_name: m.model_name || m.selected_model || '', qty: 1, price: parseFloat(m.adjusted_price || target.ledger?.total_sales || 0), total_price: parseFloat(m.adjusted_price || target.ledger?.total_sales || 0) }))
            }}
            measurements={target.measurements?.[0] || {}}
            product={products?.find(p => p.name === (target.measurements?.[0]?.model_name || target.measurements?.[0]?.selected_model))}
          />
        );
      })()}
      {/* نافذة تأكيد حذف العميل الآمنة مع فحص سلامة القيود والطلبات */}
      {DeleteConfirmComp && customerToDelete && (
        <DeleteConfirmComp
          isOpen={!!customerToDelete}
          onClose={() => setCustomerToDelete(null)}
          customer={customerToDelete}
          orders={orders}
          currency={currency}
          isDeleting={isDeleting}
          onConfirm={async () => {
            setIsDeleting(true);
            try {
              const cid = customerToDelete.customer_id || customerToDelete.id;
              if (await handleDeleteCustomer(cid, true)) setCustomerToDelete(null);
            } finally { setIsDeleting(false); }
          }}
        />
      )}
    </div>
  );
}
export default Customers;
