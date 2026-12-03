import React from 'react';
import { BOMFooter, ProductFooter } from './BOMFooter.jsx';
import { BOMBasicInfo, ProductBasicInfoForm } from './ProductBasicInfoForm.jsx';
import { BOMFabricTree, ProductBomMatrix } from './ProductBomMatrix.jsx';
import { BOMOperations, ProductCostingMatrix } from './ProductCostingMatrix.jsx';
import { ProductPricingMatrix } from './ProductPricingMatrix.jsx';

// src/features/products/components/ProductModal.jsx
// نافذة هندسة الموديلات وإدارة التكاليف (BOM Studio Orchestrator Modal)

export function ProductModal({
  isOpen,
  onClose,
  actions,
  inventory = [],
  availableCategories = [],
  availableCollections = [],
  jobRoles = [],
  onCategoryCreated
}) {
  if (!isOpen || !actions) return null;

  const {
    activeTab = "basic",
    setActiveTab,
    editId,
    modelName,
    isSaving,
    handleSaveProduct,
    computedTotalCost = 0,
    computedProfit = 0,
    activeModelCurrencyLabel = "YER"
  } = actions;

  const BasicInfoComp = ProductBasicInfoForm || BOMBasicInfo || null;
  const BomComp = ProductBomMatrix || BOMFabricTree || null;
  const CostingComp = ProductCostingMatrix || BOMOperations || null;
  const PricingComp = ProductPricingMatrix || window.BOMPricing || null;
  const FooterComp = BOMFooter || ProductFooter || null;

  const stepMap = { basic: 1, bom: 2, costing: 3, pricing: 4, 1: 1, 2: 2, 3: 3, 4: 4 };
  const step = stepMap[activeTab] || 1;
  const setStep = (s) => {
    const tabMap = { 1: "basic", 2: "bom", 3: "costing", 4: "pricing" };
    if (setActiveTab) setActiveTab(tabMap[s] || s);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[48px] pb-2 px-3 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs select-none erp-modal-backdrop" dir="rtl">
      <div className="w-full max-w-5xl max-h-[calc(100vh-3.8rem)] h-[520px] flex flex-col justify-between bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] shadow-2xl overflow-hidden shrink-0 erp-modal-enter">
        
        {/* Row 1 (Top Bar - h-9): شريط العنوان وزر الإغلاق والأدوات السياقية */}
        <div className="min-h-[48px] py-2 px-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0 bg-gradient-to-l from-rose-50/70 via-white to-white dark:from-slate-950 dark:via-slate-950 dark:to-slate-950">
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={onClose}
              className="w-7 h-7 flex items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-rose-50 dark:hover:bg-slate-700 text-slate-500 dark:text-slate-300 hover:text-rose-700 dark:hover:text-white cursor-pointer transition-colors shrink-0 text-xs font-bold"
              title="إغلاق النافذة"
            >
              ✕
            </button>
            <div className="text-[13px] font-extrabold text-slate-900 dark:text-white flex items-center gap-2 truncate">
              <span className="lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center text-xs shrink-0">🧮</span>
              <span>{editId ? `تعديل الموديل: ${modelName || ''}` : "تسجيل موديل جديد وهندسة التكاليف (BOM)"}</span>
            </div>
            {actions.smartCode && (
              <span className="text-[11px] font-mono font-bold text-rose-700 dark:text-pink-300 bg-rose-50 dark:bg-pink-950/60 px-2.5 py-0.5 rounded-full border border-rose-200 dark:border-pink-800/60 shrink-0">
                [{actions.smartCode}]
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="text-[10.5px] font-mono font-bold text-rose-700 dark:text-pink-300 bg-rose-50 dark:bg-pink-950/50 px-3 py-0.5 rounded-full border border-rose-200 dark:border-pink-800/50">
              {activeModelCurrencyLabel}
            </span>
          </div>
        </div>

        {/* Row 2 (Stepper Bar - h-9 py-1): شريط التبويب المستقل بمسافات وهوامش فاخرة تفصل الكلمات عن خط الترويسة */}
        <div className="py-2 px-4 bg-slate-50/90 dark:bg-slate-950/60 border-b border-slate-200 dark:border-slate-800 flex justify-center items-center shrink-0">
          <div dir="rtl" className="flex items-center gap-1 bg-white dark:bg-slate-800/90 p-1 rounded-full border border-slate-200 dark:border-slate-700 overflow-x-auto max-w-full">
            <button
              type="button"
              onClick={() => setStep(1)}
              className={`h-7 text-[11px] px-3 rounded-full font-bold transition-all cursor-pointer whitespace-nowrap ${
                step === 1 ? 'lp-brand-cta shadow-xs' : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-700/70'
              }`}
            >
              1. البيانات والمواصفات
            </button>
            <span className="text-slate-400 dark:text-slate-600 text-xs">←</span>
            <button
              type="button"
              onClick={() => setStep(2)}
              className={`h-7 text-[11px] px-3 rounded-full font-bold transition-all cursor-pointer whitespace-nowrap ${
                step === 2 ? 'lp-brand-cta shadow-xs' : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-700/70'
              }`}
            >
              2. شجرة الخامات (BOM)
            </button>
            <span className="text-slate-400 dark:text-slate-600 text-xs">←</span>
            <button
              type="button"
              onClick={() => setStep(3)}
              className={`h-7 text-[11px] px-3 rounded-full font-bold transition-all cursor-pointer whitespace-nowrap ${
                step === 3 ? 'lp-brand-cta shadow-xs' : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-700/70'
              }`}
            >
              3. مراحل التشغيل والتكلفة
            </button>
            <span className="text-slate-400 dark:text-slate-600 text-xs">←</span>
            <button
              type="button"
              onClick={() => setStep(4)}
              className={`h-7 text-[11px] px-3 rounded-full font-bold transition-all cursor-pointer whitespace-nowrap ${
                step === 4 ? 'lp-brand-cta shadow-xs' : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-700/70'
              }`}
            >
              4. التسعير والأرباح
            </button>
          </div>
        </div>

        {/* جسم النافذة والفوتر المرتفع الثابت */}
        <form onSubmit={handleSaveProduct} className="flex-1 flex flex-col justify-between overflow-hidden min-h-0">
          <div key={step} className="flex-1 flex flex-col overflow-hidden min-h-0 p-2.5 bg-slate-50/50 dark:bg-slate-900 erp-step-fade">
            {step === 1 && BasicInfoComp && (
              <BasicInfoComp
                actions={actions}
                availableCategories={availableCategories}
                availableCollections={availableCollections}
                onCategoryCreated={onCategoryCreated}
              />
            )}

            {step === 2 && BomComp && (
              <BomComp
                actions={actions}
                inventory={inventory}
              />
            )}

            {step === 3 && CostingComp && (
              <CostingComp
                actions={actions}
                jobRoles={jobRoles || actions.jobRoles}
              />
            )}

            {step === 4 && PricingComp && (
              <PricingComp
                actions={actions}
              />
            )}
          </div>

          {/* شريط الإجراءات والملخص المالي السفلي المرتفع */}
          {FooterComp ? (
            <FooterComp
              onClose={onClose}
              isSaving={isSaving}
              editId={editId}
              totalCost={computedTotalCost}
              expectedProfit={computedProfit}
              currencyLabel={activeModelCurrencyLabel}
            />
          ) : (
            <div className="h-9 min-h-[36px] px-3 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 flex items-center justify-between shrink-0">
              <button
                type="button"
                onClick={onClose}
                className="h-6.5 px-3 text-xs text-slate-400 hover:text-white rounded-lg border border-slate-700/60"
              >
                إلغاء
              </button>
              <div className="text-[10.5px] font-semibold text-slate-300">
                التكلفة: <span className="text-white font-mono font-bold">{computedTotalCost.toFixed(2)} {activeModelCurrencyLabel}</span> | الربح المتوقع: <span className="text-emerald-400 font-mono font-bold">{computedProfit.toFixed(2)} {activeModelCurrencyLabel}</span>
              </div>
              <button
                type="submit"
                disabled={isSaving}
                className="h-7 px-3.5 text-xs font-bold lp-brand-cta rounded-full shadow-xs flex items-center gap-1"
              >
                <span>{isSaving ? "⏳" : "💾"}</span>
                <span>{isSaving ? "جارٍ الحفظ..." : (editId ? "حفظ التعديلات" : "اعتماد وحفظ الموديل")}</span>
              </button>
            </div>
          )}
        </form>
      </div>
    </div>
  );
}

export const BOMModalLayout = ProductModal;

export default ProductModal;
