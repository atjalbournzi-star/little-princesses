import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { usersAPI } from '../../../services/api/authApi.js';
import { backupAPI, settingsAPI } from '../../../services/api/systemApi.js';
import { BrandService } from '../../../services/brandService.js';
import { CurrencyService } from '../../../services/currencyService.js';

export function useSettingsData({ showToast, canManageUsers = true, canManageBackup = true }) {
  const initialProfile = (typeof window !== 'undefined' && BrandService)
    ? BrandService.getProfile()
    : {
        name: 'نظام الإدارة المتكامل الذكي',
        shortName: 'ERP Master',
        tagline: 'نظام تخطيط موارد المؤسسات المتكامل',
        commercialRegister: '', taxNumber: '', vatEnabled: false, defaultVatRate: 0.15,
        phone: '',
        address: 'اليمن - الإدارة العامة',
        email: 'info@erp-master.com',
        logoUrl: '',
        systemIcon: '🏢'
      };

  const [formData, setFormData] = useState({
    companyName:        initialProfile.name,
    shortName:          initialProfile.shortName || 'ERP Master',
    tagline:            initialProfile.tagline || 'نظام تخطيط موارد المؤسسات المتكامل',
    commercialRegister: initialProfile.commercialRegister || '',
    taxNumber:          initialProfile.taxNumber || '',
    vatEnabled:         Boolean(initialProfile.vatEnabled),
    defaultVatRate:     Number(initialProfile.defaultVatRate ?? 0.15),
    phone:              initialProfile.phone || '',
    address:            initialProfile.address || 'اليمن - الإدارة العامة',
    fiscalDate:         localStorage.getItem('erp_fiscal_date') || '2026-01-01',
    email:              initialProfile.email || 'info@erp-master.com',
    logoUrl:            initialProfile.logoUrl || ''
  });

  const [themeMode, setThemeMode] = useState(() => {
    return localStorage.getItem('lp_theme') || (document.documentElement.classList.contains('dark') ? 'dark' : 'light');
  });

  const [sarRate, setSarRate] = useState(() => {
    return CurrencyService ? CurrencyService.getRate('SAR') : 142.0;
  });

  const [usdRate, setUsdRate] = useState(() => {
    return CurrencyService ? CurrencyService.getRate('USD') : 535.0;
  });

  const fallbackCurrencyOpts = useMemo(() => (
    CurrencyService.getSupportedCurrencies().map((c) => ({
      code: c.code,
      symbol: c.symbol,
      label: c.is_base ? `${c.name} (Base)` : c.name,
      display: `${c.code} ${c.symbol}`.trim(),
      is_base: Boolean(c.is_base),
    }))
  ), []);

  const [localCurrency, setLocalCurrency] = useState(() => {
    try {
      const stored = localStorage.getItem('erp_system_currency');
      return fallbackCurrencyOpts.find(c => c.code === stored) || fallbackCurrencyOpts[0];
    } catch(e) {
      return fallbackCurrencyOpts[0];
    }
  });

  // ── النسخ الاحتياطي والتدقيق ──
  const [backupStatus, setBackupStatus] = useState(null);
  const [loadingBackup, setLoadingBackup] = useState(false);
  const [auditLogs, setAuditLogs] = useState([]);
  const [totalLogs, setTotalLogs] = useState(0);
  const [loadingAudit, setLoadingAudit] = useState(false);
  const [auditFilter, setAuditFilter] = useState({ action: '', entity_type: '', search: '' });
  const [selectedAuditLog, setSelectedAuditLog] = useState(null);

  // ── المستخدمين والأدوار (RBAC) ──
  const [usersList, setUsersList] = useState([]);
  const [loadingUsers, setLoadingUsers] = useState(false);

  // ── قوالب الطباعة والفواتير ──
  const [printConfig, setPrintConfig] = useState(() => {
    try {
      const saved = localStorage.getItem('erp_print_config');
      return saved ? JSON.parse(saved) : {
        thermalWidth: '80mm',
        paperSize: 'A4',
        showLogo: true,
        showQr: true,
        footerText: 'شكراً لتعاملكم معنا',
        showTerms: true
      };
    } catch(e) {
      return { thermalWidth: '80mm', paperSize: 'A4', showLogo: true, showQr: true, footerText: 'شكراً لتعاملكم', showTerms: true };
    }
  });

  // ── قوالب رسائل الواتساب ──
  const [messageTemplates, setMessageTemplates] = useState(() => {
    try {
      const saved = localStorage.getItem('erp_message_templates');
      return saved ? JSON.parse(saved) : {
        newOrder: 'مرحباً {customer_name}، تم تسجيل طلبكم رقم {order_no} بنجاح. يسعدنا خدمتكم!',
        readyForDelivery: 'عميلنا العزيز {customer_name}، طلبكم رقم {order_no} جاهز للاستلام 🎀',
        paymentReceived: 'تم استلام دفعة بقيمة {amount} {currency} للطلب رقم {order_no}. شاكرين ثقتكم 💐',
        tailoringUpdate: 'مرحباً {customer_name}، فستانكم في مرحلة {stage} الآن بأيدي أمهر الخياطين ✨'
      };
    } catch(e) {
      return {
        newOrder: 'مرحباً {customer_name}، تم تسجيل طلبكم رقم {order_no} بنجاح.',
        readyForDelivery: 'عميلنا العزيز {customer_name}، طلبكم رقم {order_no} جاهز للاستلام 🎀',
        paymentReceived: 'تم استلام دفعة بقيمة {amount} {currency} للطلب {order_no}.',
        tailoringUpdate: 'مرحباً {customer_name}، فستانكم في مرحلة {stage} الآن ✨'
      };
    }
  });

  // جلب إعدادات الخادم
  useEffect(() => {
    let isMounted = true;
    const fetchSettings = async () => {
      if (settingsAPI && settingsAPI.getSettings) {
        try {
          const res = await settingsAPI.getSettings();
          if (isMounted && res && res.success && res.company) {
            setFormData(prev => ({
              ...prev,
              companyName: (BrandService && res.company.company_name)
                ? BrandService.cleanText(res.company.company_name, prev.companyName)
                : (res.company.company_name || prev.companyName),
              phone: res.company.phone || prev.phone,
              address: res.company.address || prev.address,
              fiscalDate: res.company.fiscal_date || prev.fiscalDate,
              email: res.company.email || prev.email,
              logoUrl: res.company.logo_url || prev.logoUrl,
              commercialRegister: res.company.commercial_register ?? prev.commercialRegister,
              taxNumber: res.company.tax_number ?? prev.taxNumber,
              vatEnabled: res.company.vat_enabled !== undefined ? Boolean(res.company.vat_enabled) : prev.vatEnabled,
              defaultVatRate: res.company.default_vat_rate !== undefined ? Number(res.company.default_vat_rate) : prev.defaultVatRate
            }));
            if (res.currency && res.currency.rates) {
              if (res.currency.rates.SAR) setSarRate(parseFloat(res.currency.rates.SAR));
              if (res.currency.rates.USD) setUsdRate(parseFloat(res.currency.rates.USD));
            }
          }
        } catch(e) {}
      }
      try {
        const ratesRes = await apiFetch('/api/exchange-rates').then(r => r.json());
        if (isMounted && ratesRes && ratesRes.success && ratesRes.rates) {
          if (ratesRes.rates.SAR) setSarRate(parseFloat(ratesRes.rates.SAR));
          if (ratesRes.rates.USD) setUsdRate(parseFloat(ratesRes.rates.USD));
        }
      } catch(e) {}
    };
    fetchSettings();
    return () => { isMounted = false; };
  }, []);

  // جلب المستخدمين
  const fetchUsers = useCallback(async () => {
    setLoadingUsers(true);
    try {
      if (usersAPI && usersAPI.getUsers) {
        const list = await usersAPI.getUsers();
        setUsersList(Array.isArray(list) ? list : []);
      }
    } catch(e) {
      console.error(e);
    } finally {
      setLoadingUsers(false);
    }
  }, []);

  // جلب حالة النسخ الاحتياطي
  const fetchBackupStatus = useCallback(async () => {
    if (backupAPI && backupAPI.getStatus) {
      try {
        const res = await backupAPI.getStatus();
        if (res && res.success) setBackupStatus(res);
      } catch(e) {}
    }
  }, []);

  useEffect(() => {
    if (canManageBackup) fetchBackupStatus();
    if (canManageUsers) fetchUsers();
  }, [canManageBackup, canManageUsers, fetchBackupStatus, fetchUsers]);

  return {
    formData, setFormData,
    themeMode, setThemeMode,
    sarRate, setSarRate,
    usdRate, setUsdRate,
    fallbackCurrencyOpts,
    localCurrency, setLocalCurrency,
    backupStatus, setBackupStatus,
    loadingBackup, setLoadingBackup,
    auditLogs, setAuditLogs,
    totalLogs, setTotalLogs,
    loadingAudit, setLoadingAudit,
    auditFilter, setAuditFilter,
    selectedAuditLog, setSelectedAuditLog,
    usersList, setUsersList,
    loadingUsers, setLoadingUsers,
    printConfig, setPrintConfig,
    messageTemplates, setMessageTemplates,
    fetchUsers, fetchBackupStatus
  };
}

export default useSettingsData;
