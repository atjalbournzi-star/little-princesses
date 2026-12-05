import React from 'react';
import { PurchaseHeaderForm } from './PurchaseHeaderForm.jsx';
import { PurchaseItemsTable } from './PurchaseItemsTable.jsx';
import { calcLinesVat } from '../../../utils/vatHelper.js';

// src/features/purchases/components/PurchaseInvoiceModal.jsx
// نافذة إصدار فاتورة مشتريات وتوريد جديدة (Purchases Invoice Orchestrator Modal)

export function PurchaseInvoiceModal(props) {
  const {
    isOpen, onClose, headerData, setHeaderData, genBillNo, isEditMode = false,
    setShowQuickAddSupplier, supplierDropdownRef, supplierSearch, setSupplierSearch,
    isSupplierDropdownOpen, setIsSupplierDropdownOpen, isLoadingSuppliers,
    filteredSuppliersList, handleSelectSupplier, selectedSupplierObj,
    accounts = [], handleFileUpload, setPreviewImage, setPreviewTitle,
    itemData, setItemData, emptyItem, editingIndex, setEditingIndex,
    billItems, setBillItems, rawItemsSum, grandTotal,
    isSaving, handleSaveFullBill, showToast, UNITS, inputCls, labelCls
  } = props;

  const [activeTab, setActiveTab] = React.useState('header'); // 'header' | 'items'

  if (!isOpen) return null;

  const currentBillNo = (headerData.bill_no || '').trim();
  const HeaderFormComp = PurchaseHeaderForm || null;
  const ItemsTableComp = PurchaseItemsTable || null;
  const createPortal = (typeof window !== 'undefined' && window.ReactDOM?.createPortal) ? window.ReactDOM.createPortal : null;

  const handleSubmit = (e) => {
    if (e) e.preventDefault();
    if (handleSaveFullBill) {
      handleSaveFullBill(() => {
        if (typeof onClose === 'function') onClose();
      });
    }
  };

  const modalContent = (
    <div className="fixed inset-0 w-screen h-screen z-[9999] bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs flex items-center justify-center p-4 select-none" dir="rtl">
      <div className="w-full max-w-4xl max-h-[90vh] bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] shadow-2xl flex flex-col overflow-hidden">
        
        {/* 1. الرأس الثابت (Sticky Header - shrink-0) */}
        <div className="shrink-0 bg-gradient-to-l from-rose-50/70 via-white to-white dark:from-slate-950 dark:via-slate-950 dark:to-slate-950 border-b border-slate-200 dark:border-slate-800">
          <div className="min-h-[48px] py-2 px-4 flex items-center justify-between border-b border-slate-200/80 dark:border-slate-800/80">
            <div className="flex items-center gap-2 min-w-0">
              <button
                type="button"
                onClick={onClose}
                className="w-7 h-7 flex items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-rose-50 dark:hover:bg-slate-700 text-slate-500 hover:text-rose-700 dark:text-slate-300 dark:hover:text-white cursor-pointer transition-colors shrink-0 text-xs font-bold"
                title="إغلاق النافذة"
              >
                ✕
              </button>
              <div className="text-[13px] font-extrabold text-slate-900 dark:text-white flex items-center gap-2 truncate">
                <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center text-xs shrink-0">{isEditMode ? "✏️" : "🛒"}</span>
                <span>{isEditMode ? "تعديل فاتورة مشتريات وتوريد مخزون" : "إصدار فاتورة مشتريات وتوريد مخزون جديدة"}</span>
              </div>
              {currentBillNo ? (
                <span className="text-[11px] font-mono font-bold text-rose-700 dark:text-pink-300 bg-rose-50 dark:bg-pink-950/60 px-2.5 py-0.5 rounded-full border border-rose-200 dark:border-pink-800/60 shrink-0">
                  [{currentBillNo}]
                </span>
              ) : (
                <span className="text-[10.5px] font-semibold text-slate-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 px-2.5 py-0.5 rounded-full border border-slate-200 dark:border-slate-700 shrink-0">
                  [الرقم يتولد آلياً من السيرفر]
                </span>
              )}
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <span className="text-[11px] font-mono font-bold text-rose-700 dark:text-pink-300 bg-rose-50 dark:bg-pink-950/50 px-3 py-0.5 rounded-full border border-rose-200 dark:border-pink-800/50">
                {headerData.currency || 'YER'}
              </span>
            </div>
          </div>

          <div className="py-2 px-4 bg-slate-50/90 dark:bg-slate-900/90 flex justify-center items-center">
            <div dir="rtl" className="flex items-center gap-1.5 bg-white dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700">
              <button
                type="button"
                onClick={() => setActiveTab('header')}
                className={`h-7 text-[11px] px-3.5 rounded-full font-bold transition-all cursor-pointer ${
                  activeTab === 'header'
                    ? 'lp-brand-cta shadow-xs'
                    : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-700/70'
                }`}
              >
                1. بيانات الفاتورة والمورد
              </button>
              <span className="text-slate-400 dark:text-slate-500 text-xs font-bold px-0.5">←</span>
              <button
                type="button"
                onClick={() => setActiveTab('items')}
                className={`h-7 text-[11px] px-3.5 rounded-full font-bold transition-all cursor-pointer flex items-center gap-1.5 ${
                  activeTab === 'items'
                    ? 'lp-brand-cta shadow-xs'
                    : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-700/70'
                }`}
              >
                <span>2. بنود الأصناف والتكاليف</span>
                {billItems.length > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-white/25 text-current border border-current/20 font-mono font-bold">
                    {billItems.length}
                  </span>
                )}
              </button>
            </div>
          </div>
        </div>

        {/* 2. منطقة المحتوى المتجاوبة (Scrollable Body - flex-1 overflow-y-auto p-4 space-y-3 bg-slate-50/60 dark:bg-slate-900) */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-slate-50/60 dark:bg-slate-900">
          {activeTab === 'header' && HeaderFormComp && (
            <HeaderFormComp
              headerData={headerData} setHeaderData={setHeaderData} genBillNo={genBillNo}
              setShowQuickAddSupplier={setShowQuickAddSupplier} supplierDropdownRef={supplierDropdownRef}
              supplierSearch={supplierSearch} setSupplierSearch={setSupplierSearch}
              isSupplierDropdownOpen={isSupplierDropdownOpen} setIsSupplierDropdownOpen={setIsSupplierDropdownOpen}
              isLoadingSuppliers={isLoadingSuppliers} filteredSuppliersList={filteredSuppliersList}
              handleSelectSupplier={handleSelectSupplier} selectedSupplierObj={selectedSupplierObj}
              accounts={accounts} handleFileUpload={handleFileUpload}
              setPreviewImage={setPreviewImage} setPreviewTitle={setPreviewTitle}
              inputCls={inputCls} labelCls={labelCls}
            />
          )}

          {activeTab === 'items' && ItemsTableComp && (
            <ItemsTableComp
              itemData={itemData} setItemData={setItemData} emptyItem={emptyItem}
              editingIndex={editingIndex} setEditingIndex={setEditingIndex}
              billItems={billItems} setBillItems={setBillItems} headerData={headerData} setHeaderData={setHeaderData}
              rawItemsSum={rawItemsSum} grandTotal={grandTotal} isSaving={isSaving}
              handleSaveFullBill={handleSubmit} showToast={showToast} UNITS={UNITS}
              saveButtonText={isEditMode ? "حفظ التعديلات في النظام ☁️" : undefined}
              inputCls={inputCls} labelCls={labelCls}
            />
          )}
        </div>

        {/* 3. التذييل الثابت للأزرار (Sticky Footer - shrink-0 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/80 px-4 py-3 flex items-center justify-between gap-2) */}
        <div className="shrink-0 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/80 px-4 py-3 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={onClose}
            className="h-8 px-4 text-[11px] font-bold text-slate-700 dark:text-slate-200 bg-white hover:bg-slate-100 dark:bg-slate-800 dark:hover:bg-slate-700 rounded-full border border-slate-300 dark:border-slate-700 transition cursor-pointer"
          >
            إلغاء
          </button>
          
          <div className="text-[11px] font-semibold text-slate-600 dark:text-slate-300 flex items-center gap-2">
            <span>الأصناف: <strong className="font-mono text-slate-900 dark:text-white">{billItems.length}</strong></span>
            <span className="text-slate-300 dark:text-slate-600">|</span>
            <span>الصافي الإجمالي: <strong className="font-mono text-emerald-600 dark:text-emerald-400 text-xs">{(Number(grandTotal || 0) + calcLinesVat(billItems, headerData?.discount || 0, (i) => parseFloat(i.total) || 0).totalVat).toLocaleString('en-US')} {headerData.currency || 'YER'}</strong></span>
          </div>

          <div className="flex items-center gap-2">
            {activeTab === 'header' ? (
              <>
                {billItems.length > 0 && (
                  <button type="button" onClick={handleSubmit} disabled={isSaving} className={`h-8 px-4 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition ${isSaving ? 'bg-slate-200 dark:bg-slate-700 text-slate-400 cursor-not-allowed' : 'bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer'}`}>
                    <span>{isSaving ? "⏳" : "💾"}</span>
                    <span>{isSaving ? "جارٍ الحفظ..." : (isEditMode ? "حفظ التعديلات في النظام" : "اعتماد وحفظ")}</span>
                  </button>
                )}
                <button type="button" onClick={() => setActiveTab('items')} className="lp-brand-cta h-8 px-4 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 cursor-pointer transition">
                  <span>التالي: إضافة الأصناف ({billItems.length})</span>
                  <span>←</span>
                </button>
              </>
            ) : (
              <>
                <button type="button" onClick={() => setActiveTab('header')} className="h-8 px-3.5 text-[11px] font-bold text-slate-700 dark:text-slate-200 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 rounded-full border border-slate-200 dark:border-slate-700 cursor-pointer flex items-center gap-1 transition">
                  <span>→</span>
                  <span>بيانات الفاتورة</span>
                </button>
                <button type="button" onClick={handleSubmit} disabled={isSaving || billItems.length === 0} className={`h-8 px-4 text-[11px] font-bold rounded-full shadow-xs flex items-center gap-1.5 transition ${isSaving || billItems.length === 0 ? 'bg-slate-200 dark:bg-slate-700 text-slate-400 cursor-not-allowed' : 'lp-brand-cta cursor-pointer'}`}>
                  <span>{isSaving ? "⏳" : "💾"}</span>
                  <span>{isSaving ? "جارٍ الحفظ..." : (isEditMode ? "حفظ التعديلات في النظام ☁️" : "اعتماد وحفظ الفاتورة")}</span>
                </button>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );

  if (typeof document !== 'undefined' && createPortal) {
    return createPortal(modalContent, document.body);
  }
  return modalContent;
}

export default PurchaseInvoiceModal;
