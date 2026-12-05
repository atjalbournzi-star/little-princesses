import React, { useState, useEffect } from 'react';
import { QaDefectForm } from './QaDefectForm.jsx';
import { QaComplaintForm } from './QaComplaintForm.jsx';
import { QaReturnForm } from './QaReturnForm.jsx';
import AppModal from '../../../components/ui/AppModal.jsx';

// src/features/feedback/components/QaCaseHubModal.jsx
// نافذة تسجيل حالات الجودة الموحّدة (تسجيل عيب / شكوى عميل / مرتجع) مربوطة بنفس endpoints الجودة

export function QaCaseHubModal({
  isOpen,
  onClose,
  initialCase = 'defect',
  products = [],
  defectForm,
  setDefectForm,
  onSubmitDefect,
  complaintForm,
  setComplaintForm,
  onSubmitComplaint,
  returnForm,
  setReturnForm,
  onSubmitReturn,
  currencyDisplay,
  isSubmitting,
}) {
  const [activeCase, setActiveCase] = useState(initialCase);

  useEffect(() => {
    if (isOpen) setActiveCase(initialCase || 'defect');
  }, [isOpen, initialCase]);

  if (!isOpen) return null;

  const tabs = [
    { id: 'defect', label: 'تسجيل عيب' },
    { id: 'complaint', label: 'شكوى عميل' },
    { id: 'return', label: 'مرتجع' },
  ];

  const warnIcon = (
    <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.9" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
    </svg>
  );

  return (
    <AppModal
      isOpen={isOpen}
      onClose={onClose}
      variant="ws"
      size="xl"
      backdropClassName="animate-fadeIn"
      panelClassName="max-h-[90vh] rounded-3xl"
      title="تسجيل حالة جودة (عيب / شكوى / مرتجع)"
      titleClassName="font-extrabold"
      subtitle="توثيق الحالات التشغيلية واحتساب الأثر المالي في COPQ"
      icon={warnIcon}
      closeIcon="✕"
    >
      <div className="px-5 pt-3.5 pb-3 border-b flex items-center gap-2 shrink-0" style={{ borderColor: 'var(--lp-ws-border)', backgroundColor: 'var(--lp-ws-surface-muted)' }}>
        {tabs.map((tab) => {
          const active = activeCase === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveCase(tab.id)}
              className={`no-lift flex-1 h-8.5 px-3 rounded-xl text-xs font-extrabold transition cursor-pointer ${
                active ? 'lp-brand-cta shadow-xs' : 'border'
              }`}
              style={active ? undefined : { borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)', backgroundColor: 'var(--lp-ws-surface)' }}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div className="p-5 overflow-y-auto flex-1">
        {activeCase === 'defect' && (
          <QaDefectForm
            products={products}
            defectForm={defectForm}
            setDefectForm={setDefectForm}
            onSubmit={onSubmitDefect}
            onCancel={onClose}
            currencyDisplay={currencyDisplay}
            isSubmitting={isSubmitting}
          />
        )}
        {activeCase === 'complaint' && (
          <QaComplaintForm
            complaintForm={complaintForm}
            setComplaintForm={setComplaintForm}
            onSubmit={onSubmitComplaint}
            onCancel={onClose}
            currencyDisplay={currencyDisplay}
            isSubmitting={isSubmitting}
          />
        )}
        {activeCase === 'return' && (
          <QaReturnForm
            returnForm={returnForm}
            setReturnForm={setReturnForm}
            onSubmit={onSubmitReturn}
            onCancel={onClose}
            currencyDisplay={currencyDisplay}
            isSubmitting={isSubmitting}
          />
        )}
      </div>
    </AppModal>
  );
}

export default QaCaseHubModal;
