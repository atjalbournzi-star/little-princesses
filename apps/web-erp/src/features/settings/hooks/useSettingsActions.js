import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useCallback } from 'react';
import { auditAPI, usersAPI } from '../../../services/api/authApi.js';
import { backupAPI, settingsAPI } from '../../../services/api/systemApi.js';
import { BrandService } from '../../../services/brandService.js';
import { CurrencyService } from '../../../services/currencyService.js';

export function useSettingsActions({
  formData, setFormData, themeMode, setThemeMode, sarRate, usdRate, localCurrency,
  fetchBackupStatus, fetchUsers, setAuditLogs, setTotalLogs, setLoadingAudit, showToast,
  canManageCompany = true,
}) {
  const [isSaving, setIsSaving] = useState(false);
  const [isRestoring, setIsRestoring] = useState(false);
  const [isWiping, setIsWiping] = useState(false);

  const applyTheme = useCallback((mode) => {
    setThemeMode(mode);
    try {
      localStorage.setItem('lp_theme', mode);
      if (mode === 'dark') {
        document.documentElement.classList.add('dark');
        document.body && document.body.classList.add('dark');
      } else {
        document.documentElement.classList.remove('dark');
        document.body && document.body.classList.remove('dark');
      }
      window.dispatchEvent(new CustomEvent('lp:themeChanged', { detail: { theme: mode } }));
    } catch (e) {}
  }, [setThemeMode]);

  const handleSaveProfile = useCallback(async (e) => {
    if (e && e.preventDefault) e.preventDefault();
    setIsSaving(true);
    try {
      const rates = { [CurrencyService.BASE_CURRENCY]: 1.0, SAR: parseFloat(sarRate) || 142.0, USD: parseFloat(usdRate) || 535.0 };
      if (!canManageCompany) {
        const res = await settingsAPI.updateFxRates(rates);
        if (res && res.success === false) throw new Error(res.error || res.message || 'تعذر تحديث أسعار الصرف');
        if (CurrencyService) {
          if (parseFloat(sarRate) > 0) CurrencyService.setRate('SAR', parseFloat(sarRate));
          if (parseFloat(usdRate) > 0) CurrencyService.setRate('USD', parseFloat(usdRate));
        }
        showToast && showToast(res?.message || 'تم تحديث أسعار الصرف بنجاح');
        return;
      }
      const payload = {
        company_name: formData.companyName, phone: formData.phone, address: formData.address,
        fiscal_date: formData.fiscalDate, email: formData.email, theme_mode: themeMode, logo_url: formData.logoUrl || '',
        tax_number: formData.taxNumber || '', commercial_register: formData.commercialRegister || '',
        vat_enabled: Boolean(formData.vatEnabled), default_vat_rate: Number(formData.defaultVatRate ?? 0.15),
        base_currency: localCurrency ? localCurrency.code : CurrencyService.BASE_CURRENCY, rates,
      };
      const res = settingsAPI?.saveSettings ? await settingsAPI.saveSettings(payload) : null;
      if (res && res.success === false) throw new Error(res.error || res.message || 'تعذر حفظ إعدادات المنشأة في الخادم');
      if (CurrencyService) {
        if (parseFloat(sarRate) > 0) CurrencyService.setRate('SAR', parseFloat(sarRate));
        if (parseFloat(usdRate) > 0) CurrencyService.setRate('USD', parseFloat(usdRate));
      }
      if (BrandService) {
        BrandService.saveProfile({
          name: formData.companyName, shortName: formData.shortName, tagline: formData.tagline,
          commercialRegister: formData.commercialRegister || '', taxNumber: formData.taxNumber || '',
          vatEnabled: Boolean(formData.vatEnabled), defaultVatRate: Number(formData.defaultVatRate ?? 0.15),
          phone: formData.phone, address: formData.address, email: formData.email, logoUrl: formData.logoUrl,
        });
      }
      ['erp_company_name', 'erp_phone', 'erp_address', 'erp_fiscal_date', 'erp_email'].forEach((k, idx) => {
        const v = [formData.companyName, formData.phone, formData.address, formData.fiscalDate, formData.email][idx];
        if (v) localStorage.setItem(k, v);
      });
      localStorage.setItem('lp_theme', themeMode);
      showToast && showToast(res?.message || 'تم حفظ إعدادات المنشأة والمظهر بنجاح');
    } catch (err) {
      showToast && showToast(err?.message || 'تعذر حفظ الإعدادات', 'warning');
    } finally {
      setIsSaving(false);
    }
  }, [formData, themeMode, sarRate, usdRate, localCurrency, canManageCompany, showToast]);

  const handleCreateSnapshot = useCallback(async (setLoadingBackup) => {
    setLoadingBackup(true);
    try {
      if (backupAPI && backupAPI.createSnapshot) {
        const res = await backupAPI.createSnapshot();
        if (res && res.success) {
          showToast && showToast(res.message || 'تم حفظ نقطة الاستعادة بنجاح ');
          await fetchBackupStatus();
        } else {
          showToast && showToast(res?.message || 'فشل حفظ نقطة الاستعادة', 'error');
        }
      }
    } catch (err) {
      showToast && showToast('تعذر الاتصال بالخادم لإنشاء النسخة', 'error');
    } finally {
      setLoadingBackup(false);
    }
  }, [fetchBackupStatus, showToast]);

  const handleDownloadBackup = useCallback((format = 'json') => {
    window.open(`/api/backup/export?format=${format}`, '_blank');
    showToast && showToast(`بدأ تنزيل ملف النسخة الاحتياطية (${format.toUpperCase()}) `);
  }, [showToast]);

  const handleExecuteRestore = useCallback(async (backupFileContent, onDone) => {
    if (!backupFileContent) return showToast && showToast('يرجى اختيار ملف صالح ', 'error');
    if (!window.confirm(' تنبيه أمني:\nهل أنت متأكد من استعادة هذه النسخة الاحتياطية؟ سيتم تحديث الجداول المالية والتشغيلية.')) return;
    setIsRestoring(true);
    try {
      if (backupAPI && backupAPI.restoreBackup) {
        const res = await backupAPI.restoreBackup(backupFileContent);
        if (res && res.success) {
          showToast && showToast(res.message || 'تمت استعادة البيانات بنجاح ', 'success');
          onDone && onDone();
          await fetchBackupStatus();
        } else {
          showToast && showToast(res?.message || 'فشلت عملية الاستعادة', 'error');
        }
      }
    } catch (err) {
      showToast && showToast('خطأ أثناء إرسال بيانات الاستعادة للخادم', 'error');
    } finally {
      setIsRestoring(false);
    }
  }, [fetchBackupStatus, showToast]);

  const handleFactoryReset = useCallback(async () => {
    if (!window.confirm(' تحذير عالي الخطورة:\n\nهل أنت متأكد من تصفير كافة البيانات التشغيلية؟\nسيتم مسح الطلبات والفواتير والمخزون مع الاحتفاظ بالحسابات.')) return;
    const confirmText = window.prompt("للتأكيد النهائي، يرجى كتابة كلمة 'تصفير' أدناه:");
    if (confirmText !== 'تصفير') {
      showToast && showToast('تم إلغاء عملية التصفير', 'info');
      return;
    }
    setIsWiping(true);
    try {
      const res = await apiFetch('/api/system/clear-all-data', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
      }).then((r) => r.json());
      if (res && res.success !== false) {
        ['erp_active_customer', 'cached_orders', 'offline_queue', 'lp_cached_data', 'draft_order'].forEach((k) => {
          try { localStorage.removeItem(k); } catch (e) {}
        });
        showToast && showToast('تم تصفير النظام بنجاح 100% والبدء كنسخة نظيفة!', 'success');
        setTimeout(() => window.location.reload(), 1200);
      } else {
        throw new Error(res?.error || res?.message || 'فشل تنفيذ عملية التصفير');
      }
    } catch (err) {
      showToast && showToast('خطأ أثناء التصفير: ' + (err.message || String(err)), 'error');
    } finally {
      setIsWiping(false);
    }
  }, [showToast]);

  const fetchAuditLogs = useCallback(async (filter) => {
    setLoadingAudit(true);
    try {
      if (auditAPI && auditAPI.getLogs) {
        const params = {};
        if (filter?.action) params.action = filter.action;
        if (filter?.entity_type) params.entity_type = filter.entity_type;
        if (filter?.search) params.search = filter.search;
        const res = await auditAPI.getLogs(params);
        if (res && res.success) {
          const logs = res.logs || res.data?.logs || (Array.isArray(res.data) ? res.data : []);
          const total = res.total ?? res.data?.total ?? logs.length;
          setAuditLogs(logs);
          setTotalLogs(total);
        }
      }
    } catch (e) {}
    finally { setLoadingAudit(false); }
  }, [setAuditLogs, setTotalLogs, setLoadingAudit]);

  const handleSaveUser = useCallback(async (userData, onSuccess) => {
    try {
      if (usersAPI && usersAPI.saveUser) {
        const res = await usersAPI.saveUser(userData);
        if (res && res.success) {
          showToast && showToast(res.message || 'تم حفظ بيانات المستخدم بنجاح ');
          await fetchUsers();
          onSuccess && onSuccess();
        } else {
          showToast && showToast(res?.message || 'فشل حفظ المستخدم', 'error');
        }
      }
    } catch (e) {
      showToast && showToast('خطأ في الاتصال بالخادم', 'error');
    }
  }, [fetchUsers, showToast]);

  const handleDeleteUser = useCallback(async (user) => {
    if (user.username === 'admin') return alert('لا يمكن حذف حساب المدير العام الرئيسي');
    if (!window.confirm(`هل أنت متأكد من حذف الحساب "${user.full_name || user.username}"؟`)) return;
    try {
      if (usersAPI && usersAPI.deleteUser) {
        const res = await usersAPI.deleteUser(user.id);
        if (res && res.success) {
          showToast && showToast('تم حذف المستخدم بنجاح ');
          await fetchUsers();
        } else {
          alert(res?.message || 'حدث خطأ أثناء الحذف');
        }
      }
    } catch (e) { alert('تعذر الاتصال بالخادم'); }
  }, [fetchUsers, showToast]);

  return {
    isSaving, isRestoring, isWiping,
    applyTheme, handleSaveProfile,
    handleCreateSnapshot, handleDownloadBackup,
    handleExecuteRestore, handleFactoryReset,
    fetchAuditLogs, handleSaveUser, handleDeleteUser,
  };
}

export default useSettingsActions;
