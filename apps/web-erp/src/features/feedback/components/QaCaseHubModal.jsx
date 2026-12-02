import React, { useState, useEffect } from 'react';
import { QaDefectForm } from './QaDefectForm.jsx';
import { QaComplaintForm } from './QaComplaintForm.jsx';
import { QaReturnForm } from './QaReturnForm.jsx';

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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 lp-ws-modal-backdrop backdrop-blur-sm animate-fadeIn" dir="rtl">
      <div className="absolute inset-0" onClick={onClose} />
      <div className="relative w-full max-w-xl max-h-[90vh] lp-ws-modal-card rounded-3xl overflow-hidden flex flex-col">
        <div className="lp-ws-modal-header px-5 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full lp-mini-medallion flex items-center justify-center shrink-0">
              <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.9" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
            </div>
            <div>
              <h3 className="text-sm font-extrabold">تسجيل حالة جودة (عيب / شكوى / مرتجع)</h3>
              <p className="text-[11px] opacity-85">توثيق الحالات التشغيلية واحتساب الأثر المالي في COPQ</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="no-lift w-8 h-8 rounded-full lp-radial-pill-btn flex items-center justify-center text-sm cursor-pointer"
            aria-label="إغلاق"
          >
            ✕
          </button>
        </div>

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
      </div>
    </div>
  );
}

export default QaCaseHubModal;
