import React, { useState } from 'react';
import { SizeMatricesTab } from '../components/tailoring/SizeMatricesTab.jsx';
import { AuditLogsModal } from './settings/components/AuditLogsModal.jsx';
import { BackupDatabaseTab } from './settings/components/BackupDatabaseTab.jsx';
import { CompanyProfileTab } from './settings/components/CompanyProfileTab.jsx';
import { CurrenciesSettingsTab } from './settings/components/CurrenciesSettingsTab.jsx';
import { IntegrationsSettingsTab } from './settings/components/IntegrationsSettingsTab.jsx';
import { IntegrityRadarTab } from './settings/components/IntegrityRadarTab.jsx';
import { PrintTemplatesTab } from './settings/components/PrintTemplatesTab.jsx';
import { SettingsHeader } from './settings/components/SettingsHeader.jsx';
import { UsersPermissionsTab } from './settings/components/UsersPermissionsTab.jsx';
import { useSettingsActions } from './settings/hooks/useSettingsActions.js';
import { useSettingsData } from './settings/hooks/useSettingsData.js';

export function Settings({ showToast, currency }) {
  const [activeTab, setActiveTab] = useState('company');
  const [isAuditModalOpen, setIsAuditModalOpen] = useState(false);

  // ── استدعاء الـ Hooks المعمارية ──
  const useData = useSettingsData || (() => ({}));
  const useActions = useSettingsActions || (() => ({}));

  const data = useData({ showToast });
  const {
    formData, setFormData, themeMode, setThemeMode, sarRate, setSarRate,
    usdRate, setUsdRate, fallbackCurrencyOpts, localCurrency, setLocalCurrency,
    backupStatus, loadingBackup, setLoadingBackup, auditLogs, setAuditLogs,
    totalLogs, setTotalLogs, loadingAudit, setLoadingAudit, auditFilter,
    setAuditFilter, usersList, loadingUsers, printConfig, setPrintConfig,
    messageTemplates, setMessageTemplates, fetchUsers, fetchBackupStatus
  } = data;

  const actions = useActions({
    formData, setFormData, themeMode, setThemeMode, sarRate, usdRate,
    localCurrency, fetchBackupStatus, fetchUsers, setAuditLogs, setTotalLogs,
    setLoadingAudit, showToast
  });

  const {
    isSaving, isRestoring, isWiping, applyTheme, handleSaveProfile,
    handleCreateSnapshot, handleDownloadBackup, handleExecuteRestore,
    handleFactoryReset, fetchAuditLogs, handleSaveUser, handleDeleteUser
  } = actions;

  // ── استدعاء المكونات الفرعية بأمان ──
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
      {/* الترويسة الرئيسية وشريط التبويبات */}
      {HeaderComp && (
        <HeaderComp
          activeTab={activeTab === 'general' ? 'company' : activeTab}
          setActiveTab={setActiveTab}
          backupStatus={backupStatus}
          usersCount={usersList?.length || 0}
          totalLogs={totalLogs}
          onOpenAuditLogs={() => setIsAuditModalOpen(true)}
        />
      )}

      {/* 1. تبويب هوية المنشأة والمظهر */}
      {(activeTab === 'company' || activeTab === 'general') && CompanyTab && (
        <CompanyTab
          formData={formData} setFormData={setFormData} themeMode={themeMode}
          applyTheme={applyTheme} onSave={handleSaveProfile} isSaving={isSaving} showToast={showToast}
        />
      )}

      {/* 2. تبويب المستخدمين والصلاحيات (RBAC) */}
      {activeTab === 'users' && UsersTab && (
        <UsersTab
          usersList={usersList} loadingUsers={loadingUsers}
          onSaveUser={handleSaveUser} onDeleteUser={handleDeleteUser} showToast={showToast}
        />
      )}

      {/* 3. تبويب العملات وأسعار الصرف */}
      {activeTab === 'currencies' && CurrenciesTab && (
        <CurrenciesTab
          localCurrency={localCurrency} setLocalCurrency={setLocalCurrency}
          fallbackCurrencyOpts={fallbackCurrencyOpts} sarRate={sarRate} setSarRate={setSarRate}
          usdRate={usdRate} setUsdRate={setUsdRate} onSave={handleSaveProfile}
          isSaving={isSaving} showToast={showToast}
        />
      )}

      {/* 4. تبويب قوالب الطباعة والفواتير */}
      {activeTab === 'templates' && TemplatesTab && (
        <TemplatesTab
          printConfig={printConfig} setPrintConfig={setPrintConfig}
          formData={formData} showToast={showToast}
        />
      )}

      {/* 5. تبويب تكاملات WhatsApp والإشعارات */}
      {activeTab === 'integrations' && IntegrationsTab && (
        <IntegrationsTab
          messageTemplates={messageTemplates} setMessageTemplates={setMessageTemplates} showToast={showToast}
        />
      )}

      {/* 6. تبويب النسخ الاحتياطي والكوارث */}
      {(activeTab === 'backup' || activeTab === 'audit') && BackupTab && (
        <BackupTab
          backupStatus={backupStatus} loadingBackup={loadingBackup} setLoadingBackup={setLoadingBackup}
          onCreateSnapshot={handleCreateSnapshot} onDownloadBackup={handleDownloadBackup}
          onExecuteRestore={handleExecuteRestore} onFactoryReset={handleFactoryReset}
          isRestoring={isRestoring} isWiping={isWiping} fetchBackupStatus={fetchBackupStatus}
          onOpenAuditLogs={() => setIsAuditModalOpen(true)} showToast={showToast}
        />
      )}

      {/* 7. تبويب رادار السلامة والمطابقة وقفل الفترات */}
      {activeTab === 'radar' && RadarTab && (
        <RadarTab showToast={showToast} />
      )}

      {/* 8. تبويب مصفوفة المقاسات القياسية */}
      {activeTab === 'size_matrices' && SizeMatricesTab && (
        <SizeMatricesTab showToast={showToast} />
      )}

      {/* نافذة سجلات التدقيق المنبثقة */}
      {AuditModal && (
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
