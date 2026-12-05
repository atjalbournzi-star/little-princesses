import React from 'react';
import { QaComplaintForm } from './QaComplaintForm.jsx';
import { QaReturnForm } from './QaReturnForm.jsx';
import AppModal from '../../../components/ui/AppModal';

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
        <AppModal onClose={onClose} variant="workspace" size="xl" panelClassName="p-6 space-y-4 max-h-[90vh] overflow-y-auto" headerClassName="pb-3" headerStyle={{ borderColor: 'var(--lp-ws-border)' }} title="تسجيل شكوى عميل جديدة (Customer Complaint)">
            <QaComplaintForm
              complaintForm={complaintForm}
              setComplaintForm={setComplaintForm}
              onSubmit={onSubmitComplaint}
              onCancel={onClose}
              currencyDisplay={currencyDisplay}
              isSubmitting={isSubmitting}
            />
        </AppModal>
      )}

      {activeModalType === 'return' && (
        <AppModal onClose={onClose} variant="workspace" size="xl" panelClassName="p-6 space-y-4 max-h-[90vh] overflow-y-auto" headerClassName="pb-3" headerStyle={{ borderColor: 'var(--lp-ws-border)' }} title="تسجيل مرتجع فستان وتحديد أثر COPQ">
            <QaReturnForm
              returnForm={returnForm}
              setReturnForm={setReturnForm}
              onSubmit={onSubmitReturn}
              onCancel={onClose}
              currencyDisplay={currencyDisplay}
              isSubmitting={isSubmitting}
            />
        </AppModal>
      )}
    </>
  );
}

export default QualityModalsPart3;
