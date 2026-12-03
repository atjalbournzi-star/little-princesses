import React, { useState, useEffect, useRef } from 'react';
import { WarehouseTransferForm } from './WarehouseTransferForm.jsx';
import { StockAdjustmentForm } from './StockAdjustmentForm.jsx';

// src/features/inventory/components/InventoryOpsHubModal.jsx
// نافذة العمليات المخزنية الموحدة: تبويب مناقلة مخزنية وتبويب تسوية الحوكمة

export function InventoryOpsHubModal({
  isOpen,
  onClose,
  inventory = [],
  currencyDisplay,
  transferringItem,
  onSelectTransferItem,
  transferFrom,
  setTransferFrom,
  transferTo,
  setTransferTo,
  transferQty,
  setTransferQty,
  transferNotes,
  setTransferNotes,
  isSubmittingTransfer,
  onSubmitTransfer,
  onInitTransfer,
  adjustingItem,
  onSelectAdjustItem,
  adjustType,
  setAdjustType,
  adjustWarehouseId,
  setAdjustWarehouseId,
  adjustQty,
  setAdjustQty,
  adjustReason,
  setAdjustReason,
  isSubmittingAdjust,
  onSubmitAdjust,
  onInitAdjust,
  onReconcile,
}) {
  const [activeTab, setActiveTab] = useState('transfer');
  const [isReconciling, setIsReconciling] = useState(false);
  const wasSubmittingTransfer = useRef(false);
  const wasSubmittingAdjust = useRef(false);

  useEffect(() => {
    if (!isOpen) return;
    setActiveTab('transfer');
    if (inventory.length > 0 && !transferringItem) {
      onInitTransfer?.();
    }
  }, [isOpen]);

  useEffect(() => {
    if (isOpen && activeTab === 'governance' && inventory.length > 0 && !adjustingItem) {
      onInitAdjust?.();
    }
  }, [isOpen, activeTab, inventory.length, adjustingItem]);

  useEffect(() => {
    if (wasSubmittingTransfer.current && !isSubmittingTransfer && !transferringItem && isOpen) {
      onClose?.();
    }
    wasSubmittingTransfer.current = isSubmittingTransfer;
  }, [isSubmittingTransfer, transferringItem, isOpen]);

  useEffect(() => {
    if (wasSubmittingAdjust.current && !isSubmittingAdjust && !adjustingItem && isOpen) {
      onClose?.();
    }
    wasSubmittingAdjust.current = isSubmittingAdjust;
  }, [isSubmittingAdjust, adjustingItem, isOpen]);

  if (!isOpen) return null;

  const handleRunReconcile = async () => {
    if (!onReconcile || isReconciling) return;
    setIsReconciling(true);
    try {
      await onReconcile();
    } finally {
      setIsReconciling(false);
    }
  };

  const tabClass = (isActive) =>
    `no-lift flex-1 h-9 px-3 rounded-xl text-xs font-extrabold transition flex items-center justify-center gap-2 cursor-pointer ${
      isActive ? 'lp-brand-cta shadow-xs' : 'border'
    }`;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 lp-ws-modal-backdrop backdrop-blur-md animate-fadeIn" dir="rtl">
      <div className="absolute inset-0" onClick={onClose} />
      <div className="relative w-full max-w-2xl max-h-[90vh] lp-ws-modal-card rounded-3xl overflow-hidden flex flex-col">
        {/* رأس النافذة */}
        <div className="lp-ws-modal-header px-5 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full lp-mini-medallion flex items-center justify-center shrink-0">
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.9" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
              </svg>
            </div>
            <div>
              <h3 className="text-sm font-extrabold">المناقلات والتسويات المخزنية</h3>
              <p className="text-[11px] opacity-85">تشغيل موحد للمناقلات بين المستودعات وتسويات الحوكمة والجرد</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="no-lift w-8 h-8 rounded-full flex items-center justify-center text-sm cursor-pointer lp-radial-pill-btn"
            aria-label="إغلاق"
          >
            ✕
          </button>
        </div>

        {/* تبويبان نظيفان في الأعلى */}
        <div className="px-5 pt-4 pb-3 border-b flex items-center gap-2 shrink-0" style={{ borderColor: 'var(--lp-ws-border)', backgroundColor: 'var(--lp-ws-surface-muted)' }}>
          <button
            type="button"
            onClick={() => setActiveTab('transfer')}
            className={tabClass(activeTab === 'transfer')}
            style={activeTab === 'transfer' ? undefined : { borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)', backgroundColor: 'var(--lp-ws-surface)' }}
          >
            <span>مناقلة مخزنية</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('governance')}
            className={tabClass(activeTab === 'governance')}
            style={activeTab === 'governance' ? undefined : { borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)', backgroundColor: 'var(--lp-ws-surface)' }}
          >
            <span>تسوية الحوكمة</span>
          </button>
        </div>

        {/* محتوى التبويب النشط */}
        <div className="overflow-y-auto flex-1">
          {activeTab === 'transfer' ? (
            <WarehouseTransferForm
              inventory={inventory}
              transferringItem={transferringItem}
              onSelectTransferItem={onSelectTransferItem}
              transferFrom={transferFrom}
              setTransferFrom={setTransferFrom}
              transferTo={transferTo}
              setTransferTo={setTransferTo}
              transferQty={transferQty}
              setTransferQty={setTransferQty}
              transferNotes={transferNotes}
              setTransferNotes={setTransferNotes}
              isSubmittingTransfer={isSubmittingTransfer}
              onSubmit={onSubmitTransfer}
              onCancel={onClose}
            />
          ) : (
            <div className="p-5 space-y-4">
              {/* مطابقة وتسوية الحوكمة الشاملة */}
              <div
                className="p-3.5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)' }}
              >
                <div className="space-y-0.5">
                  <div className="text-xs font-extrabold" style={{ color: 'var(--lp-ws-text)' }}>
                    مطابقة وتسوية الحوكمة الشاملة
                  </div>
                  <div className="text-[11px]" style={{ color: 'var(--lp-ws-text-muted)' }}>
                    فحص ومطابقة أرصدة المخزون المعتمدة مع سجل الحركات والقيود المحاسبية.
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleRunReconcile}
                  disabled={isReconciling}
                  className="lp-brand-cta px-4 py-2 rounded-xl text-xs font-extrabold whitespace-nowrap cursor-pointer disabled:opacity-50 shrink-0"
                >
                  {isReconciling ? 'جارٍ المطابقة...' : 'تشغيل تسوية الحوكمة'}
                </button>
              </div>

              {/* نموذج تسوية فروقات الجرد وتالف الأقمشة */}
              <div className="pt-1 border-t" style={{ borderColor: 'var(--lp-ws-border)' }}>
                <StockAdjustmentForm
                  adjustingItem={adjustingItem}
                  inventory={inventory}
                  showItemSelector
                  onSelectAdjustItem={onSelectAdjustItem}
                  adjustType={adjustType}
                  setAdjustType={setAdjustType}
                  adjustWarehouseId={adjustWarehouseId}
                  setAdjustWarehouseId={setAdjustWarehouseId}
                  adjustQty={adjustQty}
                  setAdjustQty={setAdjustQty}
                  adjustReason={adjustReason}
                  setAdjustReason={setAdjustReason}
                  isSubmittingAdjust={isSubmittingAdjust}
                  onSubmit={onSubmitAdjust}
                  onCancel={onClose}
                  currencyDisplay={currencyDisplay}
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default InventoryOpsHubModal;
