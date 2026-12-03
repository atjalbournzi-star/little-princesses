import React, { useState } from 'react';
import { CURRENCIES, PAY_METHODS, TODAY_STR_ISO } from '../config/constants.js';
import { CurrencyService } from '../services/currencyService.js';
import { inventoryUtils } from './inventory/utils/inventoryUtils.js';
import { PurchasesHeader as HeaderComp } from './purchases/components/PurchasesHeader.jsx';
import { PurchasesFilterBar as FilterBarComp } from './purchases/components/PurchasesFilterBar.jsx';
import { PurchasesTable as TableComp } from './purchases/components/PurchasesTable.jsx';
import { PurchaseInvoiceModal as InvoiceModalComp } from './purchases/components/PurchaseInvoiceModal.jsx';
import { PurchaseModal as ModalComp } from './purchases/components/PurchaseModal.jsx';
import { SupplierQuickAddModal as QuickAddModalComp } from './purchases/components/SupplierQuickAddModal.jsx';
import { usePurchaseActions } from './purchases/hooks/usePurchaseActions.js';
import { usePurchasesData } from './purchases/hooks/usePurchasesData.js';

// src/features/Purchases.jsx
// المنسق العام والمجمع الرئيسي لوحدة إدارة المشتريات والموردين (Purchases Orchestrator)
export function Purchases({
  purchases = [], setPurchases, inventory = [], setInventory,
  accounts = [], setAccounts, vouchers = [], setVouchers,
  journal = [], setJournal, showToast, currency
}) {
  const UNITS = ['متر', 'وار (ياردة)', 'سم', 'حبة (قطعة)', 'رول (طاقة)'];
  const inputCls = "w-full h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white text-xs font-medium focus:border-pink-500 outline-none transition";
  const labelCls = "block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1";

  const activeCurrDef = CurrencyService.getActiveCurrencyDef(currency);
  const defaultCurrency = activeCurrDef.display || activeCurrDef.code || (Array.isArray(CURRENCIES) ? (typeof CURRENCIES[0] === 'object' ? CURRENCIES[0].value : CURRENCIES[0]) : '');
  const defaultPayType = (typeof PAY_METHODS !== 'undefined' ? PAY_METHODS[0] : (PAY_METHODS ? PAY_METHODS[0] : 'نقدي'));
  const todayStrIso = typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : (TODAY_STR_ISO || new Date().toISOString().slice(0, 10));

  const emptyHeader = () => {
    const whs = Array.isArray(inventoryUtils?.WAREHOUSES) ? inventoryUtils.WAREHOUSES : [];
    return {
      bill_no: '', supplier_id: '', supplier: '', supplier_phone: '',
      warehouse_id: whs[0]?.id || whs[0]?.code || 'WH-MAIN',
      discount: '', notes: '', currency: defaultCurrency, exchange_rate: '', pay_type: defaultPayType,
      transfer_no: '', payment_source: '', receipt_url: '', invoice_image_url: '', date: todayStrIso,
      freight_cost: '', transfer_fees: ''
    };
  };
  const emptyItem = () => ({ item: '', unit: 'متر', qty: '', price: '', total: '' });

  const [headerData, setHeaderData] = useState(emptyHeader);
  const [itemData, setItemData] = useState(emptyItem);
  const [editingIndex, setEditingIndex] = useState(null);
  const [billItems, setBillItems] = useState([]);
  const [previewImage, setPreviewImage] = useState(null);
  const [previewTitle, setPreviewTitle] = useState('صورة المرفق');
  const [editRecord, setEditRecord] = useState(null);
  const [showQuickAddSupplier, setShowQuickAddSupplier] = useState(false);
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isEditMode, setIsEditMode] = useState(false);

  // Hooks
  const useData = usePurchasesData || (() => ({}));
  const useActions = usePurchaseActions || (() => ({}));

  const {
    suppliers, setSuppliers, isLoadingSuppliers, supplierSearch, setSupplierSearch,
    isSupplierDropdownOpen, setIsSupplierDropdownOpen, supplierDropdownRef, fetchSuppliers,
    handleSelectSupplier, filteredSuppliersList, selectedSupplierObj,
    search, setSearch, payTypeFilter, setPayTypeFilter, sortBy, setSortBy, filteredPurchases, stats
  } = useData({ purchases, setPurchases, headerData, setHeaderData, currency });

  const rawItemsSum = (billItems || []).reduce((sum, item) => sum + (Number(item.quantity || item.qty || 0) * Number(item.unit_price || item.price || item.cost || 0)), 0);
  const discountVal = parseFloat(headerData.discount) || 0;
  const shippingFees = (parseFloat(headerData.freight_cost) || 0) + (parseFloat(headerData.transfer_fees) || 0);
  const grandTotal = Math.max(0, rawItemsSum - discountVal + shippingFees);

  const {
    isSaving, editSaving, handleOpenAdd, handleOpenEdit,
    handleSaveFullBill, handleSaveEditPurchase, handleSaveEditRecord, handleDeleteRecord
  } = useActions({
    headerData, setHeaderData, emptyHeader, billItems, setBillItems, emptyItem, setItemData, setEditingIndex,
    setSupplierSearch, fetchSuppliers, purchases, setPurchases, inventory, setInventory, accounts, setAccounts,
    vouchers, setVouchers, journal, setJournal, showToast, defaultCurrency, defaultPayType, todayStrIso,
    discountVal, grandTotal, rawItemsSum, setIsEditMode, setIsAddModalOpen
  });

  const handleFileUpload = (e, field, label) => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) return showToast('حجم الصورة كبير جداً (أقصاه 5 ميجابايت) ⚠️', 'error');
    const reader = new FileReader();
    reader.onloadend = () => { setHeaderData(prev => ({ ...prev, [field]: reader.result })); showToast(`تم إرفاق ${label}`); };
    reader.readAsDataURL(file);
  };

  return (
    <div className="space-y-2 animate-fadeIn text-right text-xs" dir="rtl">
      {/* 1. ترويسة المشتريات وبطاقات المؤشرات */}
      {HeaderComp && <HeaderComp stats={stats} onOpenAdd={handleOpenAdd} payTypeFilter={payTypeFilter} setPayTypeFilter={setPayTypeFilter} />}

      {/* 2. سجل المشتريات والفلاتر */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden p-3 space-y-2.5 shadow-xs">
        {FilterBarComp && (
          <FilterBarComp
            search={search} setSearch={setSearch} payTypeFilter={payTypeFilter} setPayTypeFilter={setPayTypeFilter}
            sortBy={sortBy} setSortBy={setSortBy} filteredPurchasesCount={filteredPurchases.length} totalCount={purchases.length}
          />
        )}
        {TableComp && (
          <TableComp
            filteredPurchases={filteredPurchases} handleOpenEdit={handleOpenEdit}
            handleDeleteRecord={handleDeleteRecord} setPreviewImage={setPreviewImage} setPreviewTitle={setPreviewTitle}
          />
        )}
      </div>

      {/* 3. نافذة إصدار أو تعديل فاتورة المشتريات وتوريد المخزون (Unified Invoice Modal) */}
      {InvoiceModalComp && isAddModalOpen && (
        <InvoiceModalComp
          isOpen={isAddModalOpen} isEditMode={isEditMode}
          onClose={() => { setIsAddModalOpen(false); setIsEditMode(false); }}
          headerData={headerData} setHeaderData={setHeaderData}
          setShowQuickAddSupplier={setShowQuickAddSupplier} supplierDropdownRef={supplierDropdownRef}
          supplierSearch={supplierSearch} setSupplierSearch={setSupplierSearch}
          isSupplierDropdownOpen={isSupplierDropdownOpen} setIsSupplierDropdownOpen={setIsSupplierDropdownOpen}
          isLoadingSuppliers={isLoadingSuppliers} filteredSuppliersList={filteredSuppliersList}
          handleSelectSupplier={handleSelectSupplier} selectedSupplierObj={selectedSupplierObj}
          accounts={accounts} handleFileUpload={handleFileUpload}
          setPreviewImage={setPreviewImage} setPreviewTitle={setPreviewTitle}
          itemData={itemData} setItemData={setItemData} emptyItem={emptyItem}
          editingIndex={editingIndex} setEditingIndex={setEditingIndex}
          billItems={billItems} setBillItems={setBillItems}
          rawItemsSum={rawItemsSum} grandTotal={grandTotal}
          isSaving={isEditMode ? editSaving : isSaving}
          handleSaveFullBill={(onSuccess) => {
            if (isEditMode) {
              handleSaveEditPurchase(headerData, billItems, () => {
                setIsAddModalOpen(false); setIsEditMode(false);
                if (typeof onSuccess === 'function') onSuccess();
              });
            } else {
              handleSaveFullBill(() => {
                setIsAddModalOpen(false);
                if (typeof onSuccess === 'function') onSuccess();
              });
            }
          }}
          showToast={showToast} UNITS={UNITS} inputCls={inputCls} labelCls={labelCls}
        />
      )}

      {/* 4. نافذة معاينة الصور وتوافقية السجلات */}
      {ModalComp && (
        <ModalComp
          previewImage={previewImage} setPreviewImage={setPreviewImage}
          previewTitle={previewTitle} setPreviewTitle={setPreviewTitle}
          showToast={showToast}
        />
      )}

      {/* 5. نافذة الإضافة السريعة لمورد جديد */}
      {QuickAddModalComp && (
        <QuickAddModalComp
          show={showQuickAddSupplier} onClose={() => setShowQuickAddSupplier(false)}
          initialName={supplierSearch} suppliers={suppliers} setSuppliers={setSuppliers}
          setHeaderData={setHeaderData} setSupplierSearch={setSupplierSearch}
          setIsSupplierDropdownOpen={setIsSupplierDropdownOpen} fetchSuppliers={fetchSuppliers}
          showToast={showToast} inputCls={inputCls} labelCls={labelCls}
        />
      )}
    </div>
  );
}

export default Purchases;
