import React from 'react';
import { QaComplaintForm } from './QaComplaintForm.jsx';
import { QaReturnForm } from './QaReturnForm.jsx';

// src/features/feedback/components/QualityModalsPart3.jsx
// نوافذ تسجيل شكاوى العملاء ومرتجعات الفساتين وتحديد أثر COPQ

export function QualityModalsPart3({
  activeModalType,
  onClose,
  complaintForm,
  setComplaintForm,
  onSubmitComplaint,
  returnForm,
  setReturnForm,
  onSubmitReturn,
  currencyDisplay,
  isSubmitting,
}) {
  return (
    <>
      {activeModalType === 'complaint' && (
        <div className="fixed inset-0 lp-ws-modal-backdrop backdrop-blur-xs z-50 flex items-center justify-center p-4" dir="rtl">
          <div className="lp-ws-modal-card rounded-2xl max-w-xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--lp-ws-border)' }}>
              <h3 className="font-bold text-sm" style={{ color: 'var(--lp-ws-text)' }}>تسجيل شكوى عميل جديدة (Customer Complaint)</h3>
              <button type="button" onClick={onClose} className="font-bold cursor-pointer" style={{ color: 'var(--lp-ws-text-muted)' }}>✕</button>
            </div>
            <QaComplaintForm
              complaintForm={complaintForm}
              setComplaintForm={setComplaintForm}
              onSubmit={onSubmitComplaint}
              onCancel={onClose}
              currencyDisplay={currencyDisplay}
              isSubmitting={isSubmitting}
            />
          </div>
        </div>
      )}

      {activeModalType === 'return' && (
        <div className="fixed inset-0 lp-ws-modal-backdrop backdrop-blur-xs z-50 flex items-center justify-center p-4" dir="rtl">
          <div className="lp-ws-modal-card rounded-2xl max-w-xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--lp-ws-border)' }}>
              <h3 className="font-bold text-sm" style={{ color: 'var(--lp-ws-text)' }}>تسجيل مرتجع فستان وتحديد أثر COPQ</h3>
              <button type="button" onClick={onClose} className="font-bold cursor-pointer" style={{ color: 'var(--lp-ws-text-muted)' }}>✕</button>
            </div>
            <QaReturnForm
              returnForm={returnForm}
              setReturnForm={setReturnForm}
              onSubmit={onSubmitReturn}
              onCancel={onClose}
              currencyDisplay={currencyDisplay}
              isSubmitting={isSubmitting}
            />
          </div>
        </div>
      )}
    </>
  );
}

export default QualityModalsPart3;
