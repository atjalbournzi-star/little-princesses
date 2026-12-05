import React from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import { PortalProgressStepper } from './PortalProgressStepper.jsx';
import { PortalLiveSummaryBar } from './PortalLiveSummaryBar.jsx';

// src/features/customers/components/UnifiedCustomerModalLayout.jsx
// الإطار المركزي الموحد للبوابة المركزية المضمّنة (Embedded Central Portal) ووضع الحوار

export function UnifiedCustomerModalLayout({
  isOpen,
  onClose,
  embedded = false,
  step = 1,
  onSwitchStep,
  canJumpForward = true,
  onBlockedStepClick,
  summaryData = null,
  title,
  customerCode,
  extraHeaderLeft,
  footerRight,
  footerLeft,
  children,
}) {
  if (!isOpen && !embedded) return null;

  const StepperComp = PortalProgressStepper;
  const SummaryComp = PortalLiveSummaryBar;

  const cardBody = (
    <div
      data-testid={embedded ? 'customer-central-portal' : 'customer-modal-dialog'}
      className={
        embedded
          ? 'lp-crm-portal-card w-full flex flex-col bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-2xl shadow-sm overflow-clip'
          : 'lp-crm-portal-card w-full max-w-5xl max-h-[calc(100vh-3.4rem)] flex flex-col bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 rounded-2xl shadow-2xl overflow-hidden shrink-0'
      }
      dir="rtl"
    >
      {/* صف الترويسة الموحّد والمضغوط: العنوان + كود التسلسل + شريط التقدم المتصل + الأدوات السياقية */}
      <div className="lp-crm-portal-header min-h-[42px] py-1.5 px-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2 shrink-0 bg-slate-50 dark:bg-slate-950">
        <div className="flex items-center gap-2 min-w-0">
          {!embedded && onClose && (
            <button
              type="button"
              onClick={onClose}
              className="w-6 h-6 flex items-center justify-center rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400 hover:text-slate-950 dark:hover:text-white cursor-pointer transition-colors shrink-0 text-xs"
              title="إغلاق النافذة"
            >
              ✕
            </button>
          )}
          <div className="text-xs sm:text-[13px] font-bold text-slate-900 dark:text-white truncate">
            {title}
          </div>
          {customerCode && (
            <span className="lp-crm-kpi-chip text-[10.5px] font-mono font-bold text-fuchsia-800 dark:text-pink-300 bg-white dark:bg-slate-800/90 px-2 py-0.5 rounded-md border border-slate-200 dark:border-slate-700 shrink-0 tabular-nums">
              {String(customerCode).startsWith('[') ? customerCode : `[${customerCode}]`}
            </span>
          )}
        </div>

        {StepperComp && (
          <div className="flex items-center justify-center overflow-x-auto no-scrollbar">
            <StepperComp
              currentStep={step}
              onSwitchStep={onSwitchStep}
              canJumpForward={canJumpForward}
              onBlockedStepClick={onBlockedStepClick}
              inline
            />
          </div>
        )}

        <div className="flex items-center gap-1.5 shrink-0 min-h-[26px]">
          {extraHeaderLeft || <span className="hidden lg:inline-block w-1" aria-hidden="true" />}
        </div>
      </div>

      {/* شريط الملخص الحي في المرحلة الثالثة */}
      {step === 3 && summaryData && SummaryComp && (
        <SummaryComp summary={summaryData} compact />
      )}

      {/* منطقة المحتوى الموحدة */}
      <div className={`flex-1 ${embedded ? '' : 'overflow-y-auto custom-scrollbar'} p-2.5 sm:p-3 ${step === 2 ? 'pb-24' : 'pb-8'} space-y-2 text-slate-900 dark:text-white`}>
        {children}
      </div>

      {/* شريط الأزرار السفلية الموحّد والمثبت */}
      <div className="lp-crm-portal-footer sticky bottom-0 z-10 bg-white/95 dark:bg-slate-950/95 backdrop-blur-xs border-t border-slate-200 dark:border-slate-800 py-3 px-3.5 rounded-b-2xl flex flex-wrap items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2">{footerRight}</div>
        <div className="flex items-center gap-2">{footerLeft}</div>
      </div>
    </div>
  );

  if (embedded) {
    return <div className="w-full select-none" dir="rtl">{cardBody}</div>;
  }

  return (
    <AppModal
      isOpen={isOpen}
      onClose={onClose}
      closeOnBackdrop={false}
      closeOnEscape={false}
      variant="bare"
      zIndexClass="z-50"
      backdropClassName="items-start pt-[48px] pb-2 px-3 bg-black/60 backdrop-blur-sm select-none"
    >
      {cardBody}
    </AppModal>
  );
}

export default UnifiedCustomerModalLayout;
