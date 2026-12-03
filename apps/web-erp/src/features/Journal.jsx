import React from 'react';
import { JournalCompoundModal } from './journal/components/JournalCompoundModal.jsx';
import { JournalEditModal } from './journal/components/JournalEditModal.jsx';
import { JournalEntriesTab } from './journal/components/JournalEntriesTab.jsx';
import { JournalHeader } from './journal/components/JournalHeader.jsx';
import { JournalLedgerTab } from './journal/components/JournalLedgerTab.jsx';
import { JournalTrialBalanceTab } from './journal/components/JournalTrialBalanceTab.jsx';
import { useJournalActions } from './journal/hooks/useJournalActions.js';
import { useJournalData } from './journal/hooks/useJournalData.js';

// src/features/Journal.jsx — Orchestrator (v2.0 Modular)
// Wires hooks and renders modular sub-components. All business logic lives in journal/hooks/*.
// All UI lives in journal/components/*. Utils in journal/utils/journalUtils.js.

export function Journal({
  journal = [], setJournal,
  accounts = [], setAccounts,
  vouchers = [], setVouchers,
  showToast, currency,
  customers = [], purchases = [], employees = []
}) {
  const [activeSubTab, setActiveSubTab] = React.useState('entries');

  // ── Resolve sub-modules (with window fallbacks) ──
  const {
    ledgerAccount, setLedgerAccount,
    ledgerDateRange, setLedgerDateRange,
    ledgerSearch, setLedgerSearch,
    postingAccounts, groupedLedgerAccounts, trialBalance,
    isLedgerLoading, isTrialLoading
  } = (useJournalData || (() => ({
    ledgerAccount: 'ALL', setLedgerAccount: () => {},
    ledgerDateRange: { start: '', end: '' }, setLedgerDateRange: () => {},
    ledgerSearch: '', setLedgerSearch: () => {},
    postingAccounts: [], groupedLedgerAccounts: [],
    trialBalance: { rows: [], grand_total_debit: 0, grand_total_credit: 0, is_balanced: true, diff: 0 },
    isLedgerLoading: false, isTrialLoading: false
  })))({ journal, accounts });

  const {
    formData, setFormData, currencyCode, isBaseCurrency, isSubmitting,
    showCompoundModal, setShowCompoundModal,
    compoundForm, setCompoundForm,
    compoundLines, compoundTotals, compoundCurrCode,
    isSubmittingCompound,
    editingEntry, setEditingEntry,
    editFormData, setEditFormData,
    isSubmittingEdit, isDeletingId,
    handleSubmit, handleOpenEdit, handleSaveEdit, handleDeleteEntry,
    handleOpenCompoundModal, handleAddCompoundLine,
    handleDuplicateCompoundLine, handleDeleteCompoundLine,
    handleCompoundLineChange, handleSubmitCompound
  } = (useJournalActions || (() => ({})))({
    journal, setJournal, accounts, setAccounts,
    vouchers, setVouchers, showToast,
    customers, purchases, employees
  });

  const JournalHeaderComp       = JournalHeader       || (() => null);
  const JournalEntriesTabComp   = JournalEntriesTab   || (() => null);
  const JournalLedgerTabComp    = JournalLedgerTab    || (() => null);
  const JournalTrialBalComp     = JournalTrialBalanceTab || (() => null);
  const JournalEditModalComp    = JournalEditModal    || (() => null);
  const JournalCompoundModalComp = JournalCompoundModal || (() => null);

  return (
    <div className="space-y-2.5 animate-fadeIn text-right" dir="rtl">

      {/* ── رأس الصفحة + KPIs + تبويبات ── */}
      <JournalHeaderComp
        journal={journal}
        trialBalance={trialBalance}
        activeSubTab={activeSubTab}
        setActiveSubTab={setActiveSubTab}
      />

      {/* ── التبويب الأول: القيود اليومية ── */}
      {activeSubTab === 'entries' && (
        <JournalEntriesTabComp
          journal={journal}
          accounts={accounts}
          postingAccounts={postingAccounts}
          formData={formData}
          setFormData={setFormData}
          currencyCode={currencyCode}
          isBaseCurrency={isBaseCurrency}
          isSubmitting={isSubmitting}
          handleSubmit={handleSubmit}
          handleOpenEdit={handleOpenEdit}
          handleDeleteEntry={handleDeleteEntry}
          isDeletingId={isDeletingId}
          handleOpenCompoundModal={handleOpenCompoundModal}
        />
      )}

      {/* ── التبويب الثاني: دفتر الأستاذ العام ── */}
      {activeSubTab === 'ledger' && (
        <JournalLedgerTabComp
          postingAccounts={postingAccounts}
          ledgerAccount={ledgerAccount}
          setLedgerAccount={setLedgerAccount}
          ledgerDateRange={ledgerDateRange}
          setLedgerDateRange={setLedgerDateRange}
          ledgerSearch={ledgerSearch}
          setLedgerSearch={setLedgerSearch}
          groupedLedgerAccounts={groupedLedgerAccounts}
          isLedgerLoading={isLedgerLoading}
        />
      )}

      {/* ── التبويب الثالث: ميزان المراجعة ── */}
      {activeSubTab === 'trial_balance' && (
        <JournalTrialBalComp
          trialBalance={trialBalance}
          isTrialLoading={isTrialLoading}
        />
      )}

      {/* ── Modal: تعديل القيد ── */}
      <JournalEditModalComp
        editingEntry={editingEntry}
        editFormData={editFormData}
        setEditFormData={setEditFormData}
        handleSaveEdit={handleSaveEdit}
        setEditingEntry={setEditingEntry}
        isSubmittingEdit={isSubmittingEdit}
        postingAccounts={postingAccounts}
      />

      {/* ── Modal: قيد يومية مركب ── */}
      <JournalCompoundModalComp
        showCompoundModal={showCompoundModal}
        setShowCompoundModal={setShowCompoundModal}
        compoundForm={compoundForm}
        setCompoundForm={setCompoundForm}
        compoundLines={compoundLines}
        compoundTotals={compoundTotals}
        compoundCurrCode={compoundCurrCode}
        isSubmittingCompound={isSubmittingCompound}
        postingAccounts={postingAccounts}
        customers={customers}
        purchases={purchases}
        employees={employees}
        handleAddCompoundLine={handleAddCompoundLine}
        handleDuplicateCompoundLine={handleDuplicateCompoundLine}
        handleDeleteCompoundLine={handleDeleteCompoundLine}
        handleCompoundLineChange={handleCompoundLineChange}
        handleSubmitCompound={handleSubmitCompound}
      />

    </div>
  );
}

export default Journal;
