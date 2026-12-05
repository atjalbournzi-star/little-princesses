import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useMemo, useCallback, useRef } from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

export function usePurchasesData({ purchases, setPurchases, headerData, setHeaderData, currency }) {
  // ── حالة الموردين الديناميكية من السحابة والقائمة الذكية ──
  const [suppliers, setSuppliers] = useState([]);
  const [isLoadingSuppliers, setIsLoadingSuppliers] = useState(false);
  const [supplierSearch, setSupplierSearch] = useState('');
  const [isSupplierDropdownOpen, setIsSupplierDropdownOpen] = useState(false);
  const supplierDropdownRef = useRef(null);

  // جلب الموردين النشطين فقط مباشرة من قاعدة بيانات Supabase / PostgreSQL
  const fetchSuppliers = useCallback(async () => {
    setIsLoadingSuppliers(true);
    try {
      const res = await apiFetch('/api/suppliers');
      const data = await res.json();
      const list = (data && Array.isArray(data.data)) ? data.data : (Array.isArray(data) ? data : []);
      setSuppliers(list);
    } catch (err) {
      console.warn('Error fetching suppliers:', err);
    } finally {
      setIsLoadingSuppliers(false);
    }
  }, []);

  useEffect(() => {
    fetchSuppliers();
  }, [fetchSuppliers]);

  // إغلاق القائمة المنسدلة عند النقر خارجها
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (supplierDropdownRef.current && !supplierDropdownRef.current.contains(e.target)) {
        setIsSupplierDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSelectSupplier = useCallback((supp) => {
    setHeaderData(prev => ({
      ...prev,
      supplier_id: supp.id,
      supplier: supp.name,
      supplier_phone: supp.phone || ''
    }));
    setSupplierSearch(supp.name);
    setIsSupplierDropdownOpen(false);
  }, [setHeaderData]);

  const filteredSuppliersList = useMemo(() => {
    const q = (supplierSearch || '').trim().toLowerCase();
    if (!q) return suppliers;
    return suppliers.filter(s => 
      (s.name && s.name.toLowerCase().includes(q)) ||
      (s.phone && String(s.phone).includes(q)) ||
      (s.city && s.city.toLowerCase().includes(q))
    );
  }, [suppliers, supplierSearch]);

  const selectedSupplierObj = useMemo(() => {
    if (headerData.supplier_id) {
      return suppliers.find(s => String(s.id) === String(headerData.supplier_id));
    }
    if (headerData.supplier) {
      return suppliers.find(s => s.name === headerData.supplier);
    }
    return null;
  }, [suppliers, headerData.supplier_id, headerData.supplier]);

  // ── جلب سجل المشتريات مرة واحدة تلقائياً من السيرفر المحلي ──
  const didFetchPurchasesRef = useRef(false);
  useEffect(() => {
    if (!didFetchPurchasesRef.current && (!purchases || purchases.length === 0) && typeof setPurchases === 'function') {
      didFetchPurchasesRef.current = true;
      apiFetch('/api/purchases')
        .then(r => r.json())
        .then(d => {
          const list = (d && Array.isArray(d.data)) ? d.data : (Array.isArray(d) ? d : []);
          if (list.length > 0) {
            setPurchases(list);
          }
        })
        .catch(err => console.warn('Purchases auto-fetch warning:', err));
    }
  }, [purchases, setPurchases]);

  // ── حالات البحث والفلترة لسجل المشتريات ──
  const [search, setSearch] = useState('');
  const [payTypeFilter, setPayTypeFilter] = useState('الكل');
  const [sortBy, setSortBy] = useState('latest');
  const [isHistoryOpen, setIsHistoryOpen] = useState(true);

  // إحصائيات المؤشرات القياسية لشريط الهيدر (KPI Metrics)
  const activeCurrDef = CurrencyService.getActiveCurrencyDef(currency);
  const targetCode = activeCurrDef.code || CurrencyService.BASE_CURRENCY;
  const isBaseCurr = targetCode === CurrencyService.BASE_CURRENCY;

  const stats = useMemo(() => {
    const list = Array.isArray(purchases) ? purchases : [];
    let totalBase = 0, cashBase = 0, creditBase = 0;
    list.forEach(p => {
      if (!p || typeof p !== 'object') return;
      const pCode = CurrencyService.normalizeCode(p.currency || CurrencyService.BASE_CURRENCY);
      const isForeign = pCode !== CurrencyService.BASE_CURRENCY;
      const rate = parseFloat(p.exchange_rate) || CurrencyService.getRate(pCode);
      const tot = parseFloat(p.grand_total_yer || p.total_amount_yer || p.total || 0) || 0;
      const amountBase = tot > 0 ? (tot <= 1000 && isForeign ? tot * rate : tot) : 0;
      totalBase += amountBase;
      if (String(p.pay_type || '').includes('آجل')) {
        creditBase += amountBase;
      } else {
        cashBase += amountBase;
      }
    });
    const toTarget = (amt) => (isBaseCurr ? amt : CurrencyService.fromBase(amt, targetCode));
    return {
      totalInvoices: list.length,
      totalAmountYER: toTarget(totalBase),
      cashYER: toTarget(cashBase),
      creditYER: toTarget(creditBase),
      currencyCode: targetCode,
      currencyDisplay: activeCurrDef.display || `${targetCode} ${activeCurrDef.symbol || ''}`.trim(),
      isBaseCurrency: isBaseCurr,
    };
  }, [purchases, targetCode, isBaseCurr, activeCurrDef.display, activeCurrDef.symbol]);

  const filteredPurchases = useMemo(() => {
    const list = Array.isArray(purchases) ? purchases : [];
    const q = String(search || '').trim().toLowerCase();
    let res = list.filter(p => {
      if (!p || typeof p !== 'object') return false;
      if (payTypeFilter && payTypeFilter !== 'الكل' && p.pay_type !== payTypeFilter) return false;
      const itemName = String(p.fabric_name || p.item || p.item_name || '');
      const billNo = String(p.bill_no || p.purchase_no || '');
      const supplier = String(p.supplier || p.supplier_name || '');
      const transferNo = String(p.transfer_no || '');
      return !q ||
        billNo.toLowerCase().includes(q) ||
        supplier.toLowerCase().includes(q) ||
        itemName.toLowerCase().includes(q) ||
        transferNo.toLowerCase().includes(q);
    });

    if (sortBy === 'oldest') {
      res = [...res].sort((a, b) => new Date(a.date || a.created_at || 0) - new Date(b.date || b.created_at || 0));
    } else if (sortBy === 'amount_desc') {
      res = [...res].sort((a, b) => (parseFloat(b.grand_total_yer || b.total || 0) - parseFloat(a.grand_total_yer || a.total || 0)));
    } else if (sortBy === 'amount_asc') {
      res = [...res].sort((a, b) => (parseFloat(a.grand_total_yer || a.total || 0) - parseFloat(b.grand_total_yer || b.total || 0)));
    } else if (sortBy === 'supplier') {
      res = [...res].sort((a, b) => String(a.supplier || a.supplier_name || '').localeCompare(String(b.supplier || b.supplier_name || '')));
    }
    return res;
  }, [purchases, search, payTypeFilter, sortBy]);

  return {
    suppliers,
    setSuppliers,
    isLoadingSuppliers,
    supplierSearch,
    setSupplierSearch,
    isSupplierDropdownOpen,
    setIsSupplierDropdownOpen,
    supplierDropdownRef,
    fetchSuppliers,
    handleSelectSupplier,
    filteredSuppliersList,
    selectedSupplierObj,
    search,
    setSearch,
    payTypeFilter,
    setPayTypeFilter,
    sortBy,
    setSortBy,
    isHistoryOpen,
    setIsHistoryOpen,
    filteredPurchases,
    stats
  };
}

export default usePurchasesData;
