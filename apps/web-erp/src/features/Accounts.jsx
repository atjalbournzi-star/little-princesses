import React, { useState, useEffect } from 'react';
import { AccountModal } from './accounts/components/AccountModal.jsx';
import { AccountStatementModal } from './accounts/components/AccountStatementModal.jsx';
import { AccountsHeader } from './accounts/components/AccountsHeader.jsx';
import { AccountsTable } from './accounts/components/AccountsTable.jsx';
import { AccountsTreeView } from './accounts/components/AccountsTreeView.jsx';
import { cleanCode } from './accounts/hooks/accountHelpers.js';
import { useAccountActions } from './accounts/hooks/useAccountActions.js';
import { useAccountsData } from './accounts/hooks/useAccountsData.js';
import { CurrencyService } from '../services/currencyService.js';
// Accounts.jsx - المنسق والمجمع الرئيسي لدليل الحسابات وشجرة الحسابات
// يعتمد على: accounts/hooks/ و accounts/components/ المحملة قبله في index.html
export function Accounts({
  accounts = [], setAccounts,
  journal = [], setJournal,
  vouchers = [], setVouchers,
  showToast,
  currency = { display: 'YER ﷼', symbol: '﷼', code: 'YER' }
}) {
  // ── إعداد العملة ─────────────────────────────────────────────────────────
  const activeTargetCurr = CurrencyService
    ? CurrencyService.normalizeCode(currency)
    : (typeof currency === 'string' ? currency : (currency?.code || 'YER'));
  const isBaseCurrency = activeTargetCurr === 'YER';
  const currDef = CurrencyService
    ? CurrencyService.getCurrencyDef(activeTargetCurr)
    : { code: 'YER', display: 'YER ﷼', symbol: '﷼', decimals: 0 };
  // ── حالة واجهة المستخدم ───────────────────────────────────────────────────
  const [searchTerm, setSearchTerm] = useState('');
  const [filterType, setFilterType] = useState('ALL');
  const [maxDepthFilter, setMaxDepthFilter] = useState('ALL');
  const [expandedNodes, setExpandedNodes] = useState({
    '1': true, '2': true, '3': true, '4': true, '5': true,
    '101': true, '102': true, '103': true, '104': true, '105': true, '106': true,
    '201': true, '301': true, '302': true, '401': true, '402': true, '501': true, '502': true,
    '1111': true, '1112': true, '1121': true, '1131': true, '1141': true, '1151': true, '1152': true, '1153': true,
    '2111': true, '2121': true, '2131': true, '3111': true, '3112': true,
    '4111': true, '4121': true, '4211': true,
    '5111': true, '5121': true, '5211': true, '5221': true,
    'ACC-1': true, 'ACC-2': true, 'ACC-3': true, 'ACC-4': true, 'ACC-5': true,
    'ACC-101': true, 'ACC-102': true, 'ACC-201': true
  });
  // ── حالة النوافذ والنماذج ────────────────────────────────────────────────
  const [showModal, setShowModal] = useState(false);
  const [showAuditModal, setShowAuditModal] = useState(false);
  const [auditLogs, setAuditLogs] = useState([]);
  const [editingAccount, setEditingAccount] = useState(null);
  const [selectedDetailAcc, setSelectedDetailAcc] = useState(null);
  const [isSyncing, setIsSyncing] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [viewMode, setViewMode] = useState('tree'); // 'tree' | 'table'
  // ── نموذج الإضافة والتعديل ────────────────────────────────────────────────
  const [formData, setFormData] = useState({
    id: null, code: '', name: '', name_en: '',
    account_type: 'أصول', parent_id: '', nature: 'debit',
    is_group: 0, is_active: 1, balance: '0', notes: ''
  });
  // ── خطاف البيانات: التطبيع، الهيكلة الهرمية، الفلترة ──────────────────
  const { accountsWithRollupBalances, isChildOf, rootNodes, filterMatches } = useAccountsData({
    accounts, journal, searchTerm, filterType, maxDepthFilter
  });
  // ── التوسيع التلقائي للحسابات الأب عند تحميل البيانات ────────────────────
  useEffect(() => {
    if (accountsWithRollupBalances && accountsWithRollupBalances.length > 0) {
      setExpandedNodes(prev => {
        let changed = false;
        const next = { ...prev };
        accountsWithRollupBalances.forEach(a => {
          if (a.hasChildren || a.is_group === 1 || Number(a.level) <= 2) {
            const c = cleanCode(a.code || a.id);
            if (!next[c] || !next[a.id] || !next[`ACC-${c}`]) {
              next[c] = true; next[a.id] = true; next[`ACC-${c}`] = true;
              changed = true;
            }
          }
        });
        return changed ? next : prev;
      });
    }
  }, [accountsWithRollupBalances]);
  // ── خطاف الإجراءات: الحفظ، الحذف، المزامنة، فتح النوافذ ─────────────────
  const {
    fetchFreshAccounts, handleSyncCloudAccounts, handleCleanResetAccounts,
    handleOpenAddModal, handleOpenAddExpenseModal, handleOpenAddPartnerModal,
    handleOpenEditModal, handleParentChange, handleSaveAccount,
    handleToggleStatus, handleDeleteAccount, handleOpenAuditModal
  } = useAccountActions({
    accounts, setAccounts, setJournal, setVouchers, showToast,
    accountsWithRollupBalances, setExpandedNodes,
    formData, setFormData, editingAccount, setEditingAccount,
    setShowModal, setAuditLogs, setShowAuditModal, setIsSyncing, setIsResetting
  });
  // ── تحميل البيانات الأولي ────────────────────────────────────────────────
  useEffect(() => { fetchFreshAccounts(); }, []);
  // ── التحكم في طي/فتح العقد الشجرية ─────────────────────────────────────
  const toggleExpand = (codeOrId) => {
    const c = cleanCode(codeOrId);
    setExpandedNodes(prev => ({
      ...prev,
      [codeOrId]: !prev[codeOrId],
      [c]: !prev[c],
      [`ACC-${c}`]: !prev[`ACC-${c}`]
    }));
  };
  const expandAll = () => {
    const all = {};
    accountsWithRollupBalances.forEach(a => {
      const c = cleanCode(a.code || a.id);
      all[a.id] = true; all[a.code] = true; all[c] = true; all[`ACC-${c}`] = true;
    });
    setExpandedNodes(all);
  };
  const collapseAll = () => setExpandedNodes({});
  const handleMaxDepthChange = (depthVal) => {
    setMaxDepthFilter(depthVal);
    if (depthVal === '1') collapseAll();
    else if (depthVal === 'ALL' || depthVal === '4') expandAll();
    else {
      const maxLvl = Number(depthVal);
      const toExpand = {};
      accountsWithRollupBalances.forEach(a => {
        if (a.level < maxLvl) {
          const c = cleanCode(a.code || a.id);
          toExpand[a.id] = true; toExpand[a.code] = true; toExpand[c] = true; toExpand[`ACC-${c}`] = true;
        }
      });
      setExpandedNodes(toExpand);
    }
  };
  const handleFilterTypeChange = (typeVal) => {
    setFilterType(typeVal);
    if (typeVal !== 'ALL') expandAll();
  };
  const Header = AccountsHeader || (typeof AccountsHeader !== 'undefined' ? AccountsHeader : null);
  const TreeView = AccountsTreeView || (typeof AccountsTreeView !== 'undefined' ? AccountsTreeView : null);
  const Table = AccountsTable || (typeof AccountsTable !== 'undefined' ? AccountsTable : null);
  // ── العرض ────────────────────────────────────────────────────────────────
  return (
    <div className="space-y-1 animate-fadeIn text-right" dir="rtl">
      {Header && (
        <Header
          searchTerm={searchTerm} setSearchTerm={setSearchTerm}
          filterType={filterType} onFilterTypeChange={handleFilterTypeChange}
          maxDepthFilter={maxDepthFilter} onMaxDepthChange={handleMaxDepthChange}
          viewMode={viewMode} setViewMode={setViewMode}
          onExpandAll={expandAll} onCollapseAll={collapseAll}
          onAddAccount={() => handleOpenAddModal(null)}
          onAuditLog={handleOpenAuditModal}
          accountsCount={accountsWithRollupBalances.length}
          groupCount={accountsWithRollupBalances.filter(a => a.is_group === 1).length}
          postingCount={accountsWithRollupBalances.filter(a => a.is_group === 0).length}
        />
      )}
      {viewMode === 'tree' ? (
        TreeView && (
          <TreeView
            rootNodes={rootNodes}
            accountsWithRollupBalances={accountsWithRollupBalances}
            expandedNodes={expandedNodes} toggleExpand={toggleExpand}
            filterMatches={filterMatches} isChildOf={isChildOf}
            filterType={filterType} maxDepthFilter={maxDepthFilter} searchTerm={searchTerm}
            isBaseCurrency={isBaseCurrency} activeTargetCurr={activeTargetCurr} currDef={currDef}
            onOpenAddModal={handleOpenAddModal}
            onOpenAddExpenseModal={handleOpenAddExpenseModal}
            onOpenAddPartnerModal={handleOpenAddPartnerModal}
            onOpenEditModal={handleOpenEditModal}
            onToggleStatus={handleToggleStatus}
            onDeleteAccount={(acc) => handleDeleteAccount(acc, isChildOf)}
            onViewDetail={(acc) => setSelectedDetailAcc(acc)}
          />
        )
      ) : (
        Table && (
          <Table
            accountsWithRollupBalances={accountsWithRollupBalances}
            isBaseCurrency={isBaseCurrency} activeTargetCurr={activeTargetCurr} currDef={currDef}
            onOpenEditModal={handleOpenEditModal}
            onToggleStatus={handleToggleStatus}
            onDeleteAccount={(acc) => handleDeleteAccount(acc, isChildOf)}
            onViewDetail={(acc) => setSelectedDetailAcc(acc)}
          />
        )
      )}
      <AccountModal
        showModal={showModal} setShowModal={setShowModal}
        editingAccount={editingAccount}
        formData={formData} setFormData={setFormData}
        accountsWithRollupBalances={accountsWithRollupBalances}
        handleParentChange={handleParentChange}
        handleSaveAccount={handleSaveAccount}
      />
      <AccountStatementModal
        selectedDetailAcc={selectedDetailAcc} setSelectedDetailAcc={setSelectedDetailAcc}
        showAuditModal={showAuditModal} setShowAuditModal={setShowAuditModal}
        auditLogs={auditLogs}
        activeTargetCurr={activeTargetCurr} currDef={currDef} isBaseCurrency={isBaseCurrency}
      />
    </div>
  );
}
export default Accounts;
