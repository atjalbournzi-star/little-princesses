import React from 'react';

// src/features/products/components/BOMFooter.jsx
// شريط الإجراءات والملخص المالي السفلي الثابت لنافذة هندسة الموديلات (BOM Studio Elevated Footer)

export function BOMFooter({
  onClose,
  isSaving = false,
  editId = null,
  totalCost = 0,
  expectedProfit = 0,
  currencyLabel = "YER"
}) {
  const formattedCost = typeof totalCost === "number" ? totalCost.toFixed(2) : totalCost;
  const formattedProfit = typeof expectedProfit === "number" ? expectedProfit.toFixed(2) : expectedProfit;
  const profitNum = parseFloat(expectedProfit) || 0;
  const profitSign = profitNum > 0 ? "+" : "";

  return (
    <div className="lp-crm-portal-footer h-11 min-h-[44px] px-4 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0 select-none">
      {/* 1. يمين: زر الإلغاء */}
      <button
        type="button"
        onClick={onClose}
        className="lp-crm-btn-secondary no-lift h-8 px-4 text-xs font-bold text-slate-700 dark:text-slate-200 rounded-full border border-slate-200 dark:border-slate-700 transition cursor-pointer"
      >
        إلغاء
      </button>

      {/* 2. المنتصف: ملخص التكلفة والربح الحي */}
      <div className="text-[11px] font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-2">
        <span>التكلفة:</span>
        <span className="text-slate-900 dark:text-white font-mono font-bold">{formattedCost} {currencyLabel}</span>
        <span className="text-slate-400 dark:text-slate-600 px-0.5">|</span>
        <span>الربح المتوقع:</span>
        <span className="text-emerald-700 dark:text-emerald-400 font-mono font-bold">
          {profitSign}{formattedProfit} {currencyLabel}
        </span>
      </div>

      {/* 3. يسار: زر الحفظ الرئيسي */}
      <button
        type="submit"
        disabled={isSaving}
        className="lp-brand-cta no-lift h-8 px-4 text-xs font-bold rounded-full shadow-xs flex items-center gap-1.5 transition-all cursor-pointer disabled:opacity-50"
      >
        <span>{isSaving ? "⏳" : "💾"}</span>
        <span>{isSaving ? "جارٍ الحفظ..." : (editId ? "حفظ التعديلات" : "اعتماد وحفظ الموديل")}</span>
      </button>
    </div>
  );
}

export const ProductFooter = BOMFooter;

export default BOMFooter;
