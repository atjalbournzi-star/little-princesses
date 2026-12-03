import React from 'react';

export function StudioHeader({
  unit, onSetUnit, onAutoDetect, onExportImage, onCopyWhatsApp, onOpenJsonModal,
  syncStatus, onSaveDraft, onApprove, isDetecting = false, diagnostics,
  perpendicularLock, onTogglePerpendicularLock, showCenterline, onToggleCenterline,
  blueprintMode, onToggleBlueprintMode, backdropDim, onToggleBackdropDim,
  showUncertainty = true, onToggleUncertainty
}) {
  const res = diagnostics?.resolution || { mmPerPx: null, label: '--', grade: 'unknown' };
  const rmse = diagnostics?.rmse || 0;
  const pill = (on) => `h-7 px-2.5 rounded-full text-[10.5px] font-bold transition cursor-pointer whitespace-nowrap border ${on ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-600 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-700/70'}`;
  const secBtn = "h-8 px-3 rounded-full bg-white hover:bg-slate-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 text-[11px] font-bold flex items-center gap-1 transition cursor-pointer shrink-0";

  return (
    <header className="shrink-0 select-none" dir="rtl">
      <div className="lp-crm-portal-card min-h-[48px] py-2 px-3.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className="lp-mini-medallion w-8 h-8 rounded-full shrink-0 flex items-center justify-center">
            <svg className="w-4 h-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 7h6m0 10v-3m-3 3h.01M9 17h.01M9 14h.01M12 14h.01M15 11h.01M12 11h.01M9 11h.01M7 21h10a2 2 0 002-2V5a2 2 0 00-2-2H7a2 2 0 00-2 2v14a2 2 0 002 2z" /></svg>
          </span>
          <span className="text-[13px] font-extrabold text-slate-900 dark:text-white truncate">استوديو المقاسات</span>
          <span className="lp-crm-kpi-chip hidden sm:inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-pink-950/70 dark:text-pink-300 dark:border-pink-800/60" title={`دقة الاستشعار: ${res.label} | خطأ الإسقاط: ${rmse} px`}>
            {res.mmPerPx ? <><span className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" /><span dir="ltr">{res.mmPerPx} مم/px</span></> : 'Metrology v4.0'}
          </span>
          {syncStatus === 'saving' && <span className="text-[10.5px] text-amber-600 dark:text-amber-400 animate-pulse font-bold">جارٍ الحفظ...</span>}
          {syncStatus === 'saved' && <span className="hidden md:inline-flex text-[10.5px] text-emerald-600 dark:text-emerald-400 font-bold">تم الحفظ</span>}
        </div>

        <div className="flex items-center gap-1.5 flex-wrap">
          <div className="flex items-center gap-0.5 bg-slate-100 dark:bg-slate-800/90 p-0.5 rounded-full border border-slate-200 dark:border-slate-700">
            <button type="button" onClick={() => onToggleUncertainty && onToggleUncertainty(!showUncertainty)} className={pill(showUncertainty)} title="إظهار هامش عدم اليقين (±)">عدم اليقين (±)</button>
            <button type="button" onClick={() => onToggleBlueprintMode && onToggleBlueprintMode(!blueprintMode)} className={pill(blueprintMode)} title="شبكة CAD المليمترية">شبكة CAD</button>
            <button type="button" onClick={() => onTogglePerpendicularLock && onTogglePerpendicularLock(!perpendicularLock)} className={pill(perpendicularLock)} title="قفل تعامد 90°">تعامد 90°</button>
          </div>
          <div className="flex items-center gap-0.5 bg-slate-100 dark:bg-slate-800/90 p-0.5 rounded-full border border-slate-200 dark:border-slate-700">
            {['cm', 'mm', 'inch'].map((u) => (
              <button key={u} type="button" onClick={() => onSetUnit(u)} className={pill(unit === u)}>{u === 'cm' ? 'سم' : (u === 'mm' ? 'مم' : 'إنش')}</button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap justify-end shrink-0">
          <button type="button" onClick={onAutoDetect} disabled={isDetecting} className="h-8 px-3 rounded-full bg-amber-50 hover:bg-amber-100 dark:bg-amber-950/50 text-amber-800 dark:text-amber-200 border border-amber-200 dark:border-amber-700/60 text-[11px] font-bold transition cursor-pointer disabled:opacity-50">{isDetecting ? 'كشف...' : 'كشف A4'}</button>
          <button type="button" onClick={onSaveDraft} className={secBtn}><span className="hidden sm:inline">مسودة</span></button>
          <button type="button" onClick={onExportImage} className={secBtn}><span className="hidden md:inline">صورة</span></button>
          <button type="button" onClick={onCopyWhatsApp} className="h-8 px-3 rounded-full bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60 text-[11px] font-bold transition cursor-pointer shrink-0"><span className="hidden md:inline">واتساب</span></button>
          <button type="button" onClick={onApprove || onOpenJsonModal} className="lp-brand-cta h-8 px-4 rounded-full text-[11px] font-bold shadow-xs transition cursor-pointer shrink-0">اعتماد للمعمل</button>
        </div>
      </div>
    </header>
  );
}
export default StudioHeader;
