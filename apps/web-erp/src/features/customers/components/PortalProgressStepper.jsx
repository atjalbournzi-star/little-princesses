// src/features/customers/components/PortalProgressStepper.jsx
// شريط تقدم هندسي متصل ومولّد ديناميكياً لمراحل البوابة المركزية للعميل
import React from 'react';

export const PORTAL_STEPS = [
  { id: 1, title: 'بيانات العميل', subtitle: 'الهوية والتواصل' },
  { id: 2, title: 'المقاسات والتفصيل', subtitle: 'الموديل والمقاسات' },
  { id: 3, title: 'الحساب المالي وسند العربون', subtitle: 'التسعير والسداد' },
];

export function PortalProgressStepper({
  steps = PORTAL_STEPS,
  currentStep = 1,
  onSwitchStep,
  canJumpForward = true,
  onBlockedStepClick,
  blockedHint = 'احفظ بيانات العميل والمقاسات أولاً للانتقال إلى الحساب المالي وسند العربون',
  inline = false,
}) {
  const wrapCls = inline
    ? 'shrink-0'
    : 'py-2 px-3.5 bg-slate-50/90 dark:bg-slate-900/70 border-b border-slate-200 dark:border-slate-800 shrink-0';
  const listCls = inline
    ? 'flex items-center justify-center gap-1'
    : 'flex items-center justify-between max-w-3xl mx-auto';

  return (
    <div data-testid="portal-progress-stepper" className={wrapCls} dir="rtl">
      <ol className={listCls}>
        {steps.map((s, idx) => {
          const isCompleted = s.id < currentStep;
          const isCurrent = s.id === currentStep;
          const isBlockedForward = !isCompleted && !isCurrent && !canJumpForward;
          const isClickable = Boolean(onSwitchStep) && !isBlockedForward;

          return (
            <React.Fragment key={s.id}>
              <li className="flex items-center shrink-0">
                <button
                  type="button"
                  data-testid={`portal-step-${s.id}`}
                  aria-disabled={isBlockedForward || undefined}
                  title={isBlockedForward ? blockedHint : s.title}
                  onClick={() => {
                    if (isClickable) onSwitchStep(s.id);
                    else if (isBlockedForward && onBlockedStepClick) onBlockedStepClick(s.id, blockedHint);
                  }}
                  className={`flex items-center gap-1.5 rounded-lg transition-all ${
                    inline ? 'px-2 py-0.5' : 'px-2 py-1'
                  } ${
                    isCurrent && inline
                      ? 'lp-crm-step-active dark:bg-pink-600 text-[#FFFFFF] !text-[#FFFFFF] font-semibold shadow-xs'
                      : isClickable
                        ? 'cursor-pointer hover:bg-white/80 dark:hover:bg-slate-800/70'
                        : 'cursor-not-allowed opacity-70 hover:opacity-90'
                  }`}
                >
                  <span
                    className={`${inline ? 'w-4.5 h-4.5 text-[10px]' : 'w-6 h-6 text-[11px]'} rounded-full flex items-center justify-center font-mono border transition-all shrink-0 ${
                      isCurrent
                        ? (inline ? 'bg-white/25 text-[#FFFFFF] !text-[#FFFFFF] font-semibold border-white/40' : 'lp-crm-step-active dark:bg-pink-600 text-[#FFFFFF] !text-[#FFFFFF] font-semibold border-transparent ring-2 ring-fuchsia-400/35 dark:ring-pink-500/40')
                        : isCompleted
                          ? 'lp-crm-step-done font-extrabold dark:bg-emerald-950/70 dark:border-emerald-500 dark:text-emerald-300 border'
                          : 'bg-white font-extrabold dark:bg-slate-800 border-slate-300 dark:border-slate-700 text-slate-500 dark:text-slate-400'
                    }`}
                  >
                    {isCompleted ? (
                      <svg className="w-2.5 h-2.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                      </svg>
                    ) : (
                      s.id
                    )}
                  </span>
                  <span
                    className={`text-[11px] whitespace-nowrap leading-tight ${
                      isCurrent && inline
                        ? 'text-[#FFFFFF] !text-[#FFFFFF] font-semibold'
                        : isCurrent
                          ? 'text-slate-900 dark:text-[#FFFFFF] font-semibold'
                          : isCompleted
                            ? 'font-bold text-fuchsia-800 dark:text-emerald-300'
                            : 'font-bold text-slate-600 dark:text-slate-400'
                    }`}
                  >
                    {s.title}
                  </span>
                </button>
              </li>
              {idx < steps.length - 1 && (
                <li aria-hidden="true" className={inline ? 'w-4 sm:w-6 shrink-0' : 'flex-1 mx-2 sm:mx-3'}>
                  <div className="h-0.5 w-full rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full transition-all duration-300 ${
                        isCompleted
                          ? 'w-full lp-crm-step-line-done dark:bg-emerald-500'
                          : isCurrent
                            ? 'w-1/2 lp-crm-step-line-done dark:bg-pink-500/60'
                            : 'w-0'
                      }`}
                    />
                  </div>
                </li>
              )}
            </React.Fragment>
          );
        })}
      </ol>
    </div>
  );
}

export default PortalProgressStepper;
