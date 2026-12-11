import React, { useState } from 'react';
import { PrintModal } from '../components/PrintModal.jsx';
import { JournalVoucherModal } from './vouchers/components/JournalVoucherModal.jsx';
import { PaymentVoucherModal } from './vouchers/components/PaymentVoucherModal.jsx';
import { ReceiptVoucherModal } from './vouchers/components/ReceiptVoucherModal.jsx';
import { VoucherReversalModal } from './vouchers/components/VoucherReversalModal.jsx';
import { VoucherViewModal } from './vouchers/components/VoucherViewModal.jsx';
import { VouchersFilterBar } from './vouchers/components/VouchersFilterBar.jsx';
import { VouchersHeader } from './vouchers/components/VouchersHeader.jsx';
import { VouchersTable } from './vouchers/components/VouchersTable.jsx';
import { useVoucherOperations } from './vouchers/hooks/useVoucherOperations.js';
import { useVouchersData } from './vouchers/hooks/useVouchersData.js';
import { CurrencyService } from '../services/currencyService.js';
import { getLocalTodayIso } from '../config/constants.js';

export function Vouchers({
  vouchers = [], setVouchers, accounts = [], setAccounts,
  journal = [], setJournal, showToast, customers = [], setCustomers,
  orders = [], setOrders, currency, expenses = [], setExpenses,
  purchases = [], employees = []
}) {
  const activeDef = CurrencyService.getActiveCurrencyDef(currency);
  const {
    currencyDisplay = `${activeDef.code} ${activeDef.symbol}`.trim(), activeTargetCurr = activeDef.code,
    search = '', setSearch = () => {}, typeFilter = 'الكل', setTypeFilter = () => {},
    isRefreshing = false, loading = false, fetchError = null,
    partnerAccounts = [], getCleanPartnerName = () => '', findPartnerAccount = () => null,
    normalizeVoucher = (v) => v, filteredVouchers = [],
    totals = { receipts: 0, payments: 0, net: 0, count: 0 },
    stats = { totalCount: 0, totalIn: 0, totalOut: 0, netCash: 0 },
    refreshVouchers = () => {}
  } = (useVouchersData ? useVouchersData({ vouchers, setVouchers, accounts, setAccounts, currency }) : {}) || {};

  const {
    reversingVoucher = null, reversalReason = '', setReversalReason = () => {}, isReversing = false,
    handleOpenReverseModal = () => {}, handleConfirmReverse = () => {},
    isSubmittingVoucher = false, handleSaveNewVoucher = () => {}, handleSendWhatsAppNotification = () => {}
  } = (useVoucherOperations ? useVoucherOperations({ setVouchers, setJournal, setAccounts, setExpenses, setOrders, setCustomers, showToast }) : {}) || {};

  const [showReceiptModal, setShowReceiptModal] = useState(false);
  const [capitalMode, setCapitalMode] = useState(false);
  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [showCompoundModal, setShowCompoundModal] = useState(false);
  const [viewVoucher, setViewVoucher] = useState(null);
  const [printVoucher, setPrintVoucher] = useState(null);

  return (
    <div className="flex-1 flex flex-col space-y-2.5 animate-fadeIn text-right" dir="rtl">
      <VouchersHeader
        totals={totals} stats={stats}
        vouchersCount={totals?.count || stats?.totalCount || (filteredVouchers || []).length}
        onOpenReceiptModal={() => { setCapitalMode(false); setShowReceiptModal(true); }}
        onOpenPaymentModal={() => setShowPaymentModal(true)}
        onOpenCompoundModal={() => setShowCompoundModal(true)}
        onOpenCapitalDeposit={() => { setCapitalMode(true); setShowReceiptModal(true); }}
      />

      <div className="lp-crm-portal-card flex-1 flex flex-col bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 overflow-hidden p-3.5 space-y-3">
        <VouchersFilterBar
          search={search} setSearch={setSearch}
          typeFilter={typeFilter} setTypeFilter={setTypeFilter}
          isRefreshing={isRefreshing} onRefresh={refreshVouchers}
          filteredCount={(filteredVouchers || []).length}
        />

        {loading && (!filteredVouchers || filteredVouchers.length === 0) ? (
          <div className="flex flex-col items-center justify-center py-12 text-center text-slate-500">
            <div className="w-7 h-7 border-2 border-fuchsia-500/30 border-t-fuchsia-600 rounded-full animate-spin mb-2" />
            <p className="text-xs font-bold text-slate-700 dark:text-slate-300">جاري تحميل السندات والمعاملات المالية...</p>
          </div>
        ) : fetchError ? (
          <div className="flex flex-col items-center justify-center py-10 text-center text-rose-600 dark:text-rose-400 bg-rose-50/60 dark:bg-rose-950/20 rounded-2xl border border-rose-200 dark:border-rose-800/40 m-2 p-6">
            <p className="text-xs font-bold mb-3">{fetchError}</p>
            <button type="button" onClick={refreshVouchers} className="lp-brand-cta no-lift h-8 px-4 rounded-full text-xs font-bold cursor-pointer">
              إعادة المحاولة
            </button>
          </div>
        ) : (
          <VouchersTable
            vouchers={filteredVouchers || []} accounts={accounts}
            activeTargetCurr={activeTargetCurr} currencyDisplay={currencyDisplay}
            onViewVoucher={setViewVoucher}
            onOpenReverseModal={(v) => handleOpenReverseModal(v, normalizeVoucher)}
            onSendWhatsApp={(v) => handleSendWhatsAppNotification(v, customers)}
          />
        )}
      </div>

      <ReceiptVoucherModal
        isOpen={showReceiptModal} isCapitalMode={capitalMode}
        onClose={() => { setShowReceiptModal(false); setCapitalMode(false); }}
        accounts={accounts} customers={customers} partnerAccounts={partnerAccounts}
        getCleanPartnerName={getCleanPartnerName} findPartnerAccount={findPartnerAccount}
        onSaveVoucher={handleSaveNewVoucher} isSubmitting={isSubmittingVoucher} showToast={showToast}
      />

      <PaymentVoucherModal
        isOpen={showPaymentModal} onClose={() => setShowPaymentModal(false)}
        accounts={accounts} purchases={purchases} employees={employees}
        partnerAccounts={partnerAccounts} getCleanPartnerName={getCleanPartnerName}
        findPartnerAccount={findPartnerAccount} onSaveVoucher={handleSaveNewVoucher}
        isSubmitting={isSubmittingVoucher} showToast={showToast}
      />

      <JournalVoucherModal
        isOpen={showCompoundModal} onClose={() => setShowCompoundModal(false)}
        accounts={accounts} customers={customers} purchases={purchases}
        employees={employees} setJournal={setJournal} setAccounts={setAccounts}
        showToast={showToast}
      />

      <VoucherViewModal voucher={viewVoucher} onClose={() => setViewVoucher(null)} onPrint={(v) => setPrintVoucher(v)} />

      <VoucherReversalModal
        voucher={reversingVoucher} reversalReason={reversalReason}
        setReversalReason={setReversalReason} isReversing={isReversing}
        onConfirm={handleConfirmReverse} onClose={() => handleOpenReverseModal(null)}
      />

      {printVoucher && typeof PrintModal !== 'undefined' && (
        <PrintModal
          isOpen={!!printVoucher} onClose={() => setPrintVoucher(null)}
          order={{
            order_no: printVoucher.v_no || `VOUCH-${printVoucher.id}`,
            customer_name: printVoucher.party || 'عميل / مورد',
            product_name: printVoucher.v_type || printVoucher.type || 'سند مالي',
            total: parseFloat(printVoucher.amount || 0),
            paid: parseFloat(printVoucher.amount || 0),
            currency: printVoucher.currency || currencyDisplay,
            order_date: printVoucher.date || getLocalTodayIso(),
            notes: printVoucher.notes || 'سند مالي معتمد'
          }}
          defaultTemplate="thermal"
        />
      )}
    </div>
  );
}
export const FinancialVouchersTab = Vouchers;
export const VouchersTab = Vouchers;
export default Vouchers;
