import React, { useState, useEffect, useMemo } from 'react';
import { canAccessSettingsTab } from '../config/rbac.js';
import { SizeMatricesTab } from '../components/tailoring/SizeMatricesTab.jsx';
import { AuditLogsModal } from './settings/components/AuditLogsModal.jsx';
import { BackupDatabaseTab } from './settings/components/BackupDatabaseTab.jsx';
import { CompanyProfileTab } from './settings/components/CompanyProfileTab.jsx';
import { CurrenciesSettingsTab } from './settings/components/CurrenciesSettingsTab.jsx';
import { IntegrationsSettingsTab } from './settings/components/IntegrationsSettingsTab.jsx';
import { IntegrityRadarTab } from './settings/components/IntegrityRadarTab.jsx';
import { ZatcaWorkspace } from './eco1/ZatcaWorkspace.jsx';
import { AccountSecurityTab } from './settings/components/AccountSecurityTab.jsx';
import { PrintTemplatesTab } from './settings/components/PrintTemplatesTab.jsx';
import { SettingsHeader } from './settings/components/SettingsHeader.jsx';
import { UsersPermissionsTab } from './settings/components/UsersPermissionsTab.jsx';
import { useSettingsActions } from './settings/hooks/useSettingsActions.js';
import { useSettingsData } from './settings/hooks/useSettingsData.js';

const ORDERED_TABS = ['company', 'currencies', 'zatca', 'users', 'security', 'radar', 'templates', 'size_matrices', 'integrations', 'backup'];

export function Settings({ currentUser, showToast, currency }) {
  const resolvedUser = useMemo(() => {
    if (currentUser) return currentUser;
    try { return JSON.parse(localStorage.getItem('erp_active_user') || 'null'); } catch { return null; }
  }, [currentUser]);

  const canTab = (id) => !resolvedUser || canAccessSettingsTab(resolvedUser, id);
  const firstAllowedTab = ORDERED_TABS.find((id) => canTab(id)) || 'currencies';
  const [activeTab, setActiveTab] = useState(firstAllowedTab);
  const [isAuditModalOpen, setIsAuditModalOpen] = useState(false);

  useEffect(() => {
    if (activeTab !== 'audit' && !canTab(activeTab)) {
      setActiveTab(firstAllowedTab);
    }
  }, [activeTab, firstAllowedTab]);

  const useData = useSettingsData || (() => ({}));
  const useActions = useSettingsActions || (() => ({}));

  const data = useData({
    showToast,
    canManageUsers: canTab('users'),
    canManageBackup: canTab('backup'),
  });
  const {
    formData, setFormData, themeMode, setThemeMode, sarRate, setSarRate,
    usdRate, setUsdRate, fallbackCurrencyOpts, localCurrency, setLocalCurrency,
    backupStatus, loadingBackup, setLoadingBackup, auditLogs, setAuditLogs,
    totalLogs, setTotalLogs, loadingAudit, setLoadingAudit, auditFilter,
    setAuditFilter, usersList, loadingUsers, printConfig, setPrintConfig,
    messageTemplates, setMessageTemplates, fetchUsers, fetchBackupStatus,
  } = data;

  const actions = useActions({
    formData, setFormData, themeMode, setThemeMode, sarRate, usdRate,
    localCurrency, fetchBackupStatus, fetchUsers, setAuditLogs, setTotalLogs,
    setLoadingAudit, showToast, canManageCompany: canTab('company'),
  });

  const {
    isSaving, isRestoring, isWiping, applyTheme, handleSaveProfile,
    handleCreateSnapshot, handleDownloadBackup, handleExecuteRestore,
    handleFactoryReset, fetchAuditLogs, handleSaveUser, handleDeleteUser,
  } = actions;

  const HeaderComp = SettingsHeader;
  const CompanyTab = CompanyProfileTab;
  const UsersTab = UsersPermissionsTab;
  const CurrenciesTab = CurrenciesSettingsTab;
  const TemplatesTab = PrintTemplatesTab;
  const IntegrationsTab = IntegrationsSettingsTab;
  const BackupTab = BackupDatabaseTab;
  const RadarTab = IntegrityRadarTab;
  const AuditModal = AuditLogsModal;

  return (
    <div className="space-y-2.5 animate-fadeIn select-none text-right" dir="rtl">
      {HeaderComp && (
        <HeaderComp
          currentUser={resolvedUser}
          activeTab={activeTab === 'general' ? 'company' : activeTab}
          setActiveTab={setActiveTab}
          backupStatus={backupStatus}
          usersCount={usersList?.length || 0}
          totalLogs={totalLogs}
          onOpenAuditLogs={canTab('audit') ? () => setIsAuditModalOpen(true) : null}
        />
      )}

      {(activeTab === 'company' || activeTab === 'general') && canTab('company') && CompanyTab && (
        <CompanyTab
          formData={formData} setFormData={setFormData} themeMode={themeMode}
          applyTheme={applyTheme} onSave={handleSaveProfile} isSaving={isSaving} showToast={showToast}
        />
      )}

      {activeTab === 'users' && canTab('users') && UsersTab && (
        <UsersTab
          usersList={usersList} loadingUsers={loadingUsers}
          onSaveUser={handleSaveUser} onDeleteUser={handleDeleteUser} showToast={showToast}
        />
      )}

      {activeTab === 'currencies' && canTab('currencies') && CurrenciesTab && (
        <CurrenciesTab
          localCurrency={localCurrency} setLocalCurrency={setLocalCurrency}
          fallbackCurrencyOpts={fallbackCurrencyOpts} sarRate={sarRate} setSarRate={setSarRate}
          usdRate={usdRate} setUsdRate={setUsdRate} onSave={handleSaveProfile}
          isSaving={isSaving} showToast={showToast}
        />
      )}

      {activeTab === 'templates' && canTab('templates') && TemplatesTab && (
        <TemplatesTab
          printConfig={printConfig} setPrintConfig={setPrintConfig}
          formData={formData} showToast={showToast}
        />
      )}

      {activeTab === 'integrations' && canTab('integrations') && IntegrationsTab && (
        <IntegrationsTab
          messageTemplates={messageTemplates} setMessageTemplates={setMessageTemplates} showToast={showToast}
        />
      )}

      {activeTab === 'backup' && canTab('backup') && BackupTab && (
        <BackupTab
          backupStatus={backupStatus} loadingBackup={loadingBackup} setLoadingBackup={setLoadingBackup}
          onCreateSnapshot={handleCreateSnapshot} onDownloadBackup={handleDownloadBackup}
          onExecuteRestore={handleExecuteRestore} onFactoryReset={handleFactoryReset}
          isRestoring={isRestoring} isWiping={isWiping} fetchBackupStatus={fetchBackupStatus}
          onOpenAuditLogs={canTab('audit') ? () => setIsAuditModalOpen(true) : null} showToast={showToast}
        />
      )}

      {activeTab === 'radar' && canTab('radar') && RadarTab && (
        <RadarTab showToast={showToast} />
      )}

      {activeTab === 'size_matrices' && canTab('size_matrices') && SizeMatricesTab && (
        <SizeMatricesTab showToast={showToast} />
      )}

      {activeTab === 'zatca' && canTab('zatca') && (
        <ZatcaWorkspace currentUser={resolvedUser} showToast={showToast} />
      )}

      {activeTab === 'security' && canTab('security') && (
        <AccountSecurityTab currentUser={resolvedUser} showToast={showToast} />
      )}

      {AuditModal && canTab('audit') && (
        <AuditModal
          isOpen={isAuditModalOpen || activeTab === 'audit'} onClose={() => setIsAuditModalOpen(false)}
          auditLogs={auditLogs} totalLogs={totalLogs} loadingAudit={loadingAudit}
          auditFilter={auditFilter} setAuditFilter={setAuditFilter} fetchAuditLogs={fetchAuditLogs}
        />
      )}
    </div>
  );
}

export default Settings;
