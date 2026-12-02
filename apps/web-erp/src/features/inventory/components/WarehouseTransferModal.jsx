import React from 'react';
import { WarehouseTransferForm } from './WarehouseTransferForm.jsx';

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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 lp-ws-modal-backdrop backdrop-blur-md animate-fadeIn" dir="rtl">
      <div className="relative w-full max-w-lg lp-ws-modal-card rounded-3xl overflow-hidden">
        <div className="lp-ws-modal-header p-5 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full lp-mini-medallion flex items-center justify-center shrink-0">
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.9" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
              </svg>
            </div>
            <div>
              <h3 className="text-sm font-bold">مناقلة المخزون بين الفروع والمستودعات</h3>
              <p className="text-[11px] opacity-85">نقل كميات معتمدة بين المستودعات والفروع</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setTransferringItem(null)}
            className="no-lift w-8 h-8 rounded-full lp-radial-pill-btn flex items-center justify-center transition cursor-pointer"
          >
            ✕
          </button>
        </div>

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
      </div>
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = WarehouseTransferModal;
}

export default WarehouseTransferModal;
