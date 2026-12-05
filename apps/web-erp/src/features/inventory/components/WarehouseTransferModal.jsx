import React from 'react';
import { WarehouseTransferForm } from './WarehouseTransferForm.jsx';
import AppModal from '../../../components/ui/AppModal.jsx';

// src/features/inventory/components/WarehouseTransferModal.jsx
// نافذة مناقلة المخزون بين الفروع والمستودعات (عند الفتح المباشر من صف الجدول)

export function WarehouseTransferModal({
  inventory = [],
  transferringItem,
  setTransferringItem,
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
  onSubmit,
}) {
  if (!transferringItem) return null;

  const transferIcon = (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.9" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
    </svg>
  );

  return (
    <AppModal
      isOpen={Boolean(transferringItem)}
      onClose={() => setTransferringItem(null)}
      variant="ws"
      size="lg"
      closeOnBackdrop={false}
      backdropClassName="backdrop-blur-md animate-fadeIn"
      panelClassName="rounded-3xl"
      headerClassName="p-5"
      title="مناقلة المخزون بين الفروع والمستودعات"
      subtitle="نقل كميات معتمدة بين المستودعات والفروع"
      iconWrapClassName="w-10 h-10 rounded-full lp-mini-medallion flex items-center justify-center shrink-0"
      icon={transferIcon}
      closeIcon="✕"
    >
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
        onSubmit={onSubmit}
        onCancel={() => setTransferringItem(null)}
      />
    </AppModal>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = WarehouseTransferModal;
}

export default WarehouseTransferModal;
