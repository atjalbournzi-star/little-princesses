import React from 'react';
import { StockAdjustmentForm } from './StockAdjustmentForm.jsx';
import AppModal from '../../../components/ui/AppModal.jsx';

// src/features/inventory/components/StockAdjustmentModal.jsx
// نافذة تسوية فوارق الجرد وتالف الأقمشة وتوليد القيود المحاسبية التلقائية

export function StockAdjustmentModal({
  adjustingItem,
  setAdjustingItem,
  adjustType,
  setAdjustType,
  adjustWarehouseId,
  setAdjustWarehouseId,
  adjustQty,
  setAdjustQty,
  adjustReason,
  setAdjustReason,
  isSubmittingAdjust,
  onSubmit,
  currencyDisplay,
}) {
  if (!adjustingItem) return null;

  const scaleIcon = (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.9" d="M3 6l3 1m0 0l-3 9a5.002 5.002 0 006.001 0M6 7l3 9M6 7l6-2m6 2l3-1m-3 1l-3 9a5.002 5.002 0 006.001 0M18 7l3 9m-3-9l-6-2m0-2v2m0 16V5m0 16H9m3 0h3" />
    </svg>
  );

  return (
    <AppModal
      isOpen={Boolean(adjustingItem)}
      onClose={() => setAdjustingItem(null)}
      variant="ws"
      size="lg"
      closeOnBackdrop={false}
      backdropClassName="backdrop-blur-md animate-fadeIn"
      panelClassName="rounded-3xl"
      headerClassName="p-5"
      title="تسوية فروقات الجرد وتالف الأقمشة"
      subtitle="توليد قيد محاسبي مزدوج تلقائي في حسابات المخزون والتوالف"
      iconWrapClassName="w-10 h-10 rounded-full lp-mini-medallion flex items-center justify-center shrink-0"
      icon={scaleIcon}
      closeIcon="✕"
    >
      <div className="p-6">
        <StockAdjustmentForm
          adjustingItem={adjustingItem}
          adjustType={adjustType}
          setAdjustType={setAdjustType}
          adjustWarehouseId={adjustWarehouseId}
          setAdjustWarehouseId={setAdjustWarehouseId}
          adjustQty={adjustQty}
          setAdjustQty={setAdjustQty}
          adjustReason={adjustReason}
          setAdjustReason={setAdjustReason}
          isSubmittingAdjust={isSubmittingAdjust}
          onSubmit={onSubmit}
          onCancel={() => setAdjustingItem(null)}
          currencyDisplay={currencyDisplay}
        />
      </div>
    </AppModal>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = StockAdjustmentModal;
}

export default StockAdjustmentModal;
