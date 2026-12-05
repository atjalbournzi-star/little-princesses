import React from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import { Header } from '../../../components/Header.jsx';

/**
 * ModelImageModal.jsx - معاينة وتكبير صورة الموديل وتفاصيل التصميم
 * Little Princesses ERP - Production Floor Architecture
 */

export function ModelImageModal({ isOpen, onClose, product, imageUrl, modelName }) {
  if (!isOpen) return null;

  const title = modelName || product?.model_name || product?.name || 'معاينة الموديل';
  const img = imageUrl || product?.image_url;
  const sku = product?.sku || product?.design_code || product?.model_no || '';
  const category = product?.category || product?.subcategory || 'أزياء فاخرة';

  return (
    <AppModal isOpen={isOpen} onClose={onClose} variant="bare" zIndexClass="z-50" backdropClassName="p-4 bg-black/60 backdrop-blur-xs animate-fadeIn">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] max-w-lg w-full overflow-hidden shadow-2xl border border-slate-200 dark:border-slate-700" onClick={e => e.stopPropagation()}>
        {/* Header */}
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-xl">👗</span>
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">{title}</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">{category} {sku ? `• رمز: ${sku}` : ''}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center transition cursor-pointer text-xs font-bold"
          >
            ✕
          </button>
        </div>

        {/* Image Preview Container */}
        <div className="p-4 flex items-center justify-center bg-slate-50 dark:bg-[#0B132B]/70 min-h-[300px] max-h-[460px] overflow-hidden">
          {img ? (
            <img
              src={img}
              alt={title}
              className="max-h-[420px] max-w-full rounded-2xl object-contain shadow-md"
              onError={e => {
                e.target.onerror = null;
                e.target.style.display = 'none';
                e.target.parentNode.innerHTML = '<div class="text-center p-8 text-slate-500 dark:text-slate-400"><span class="text-4xl block mb-2">👗</span><span>تعذر تحميل الصورة الأصلية للموديل</span></div>';
              }}
            />
          ) : (
            <div className="text-center p-12 text-slate-500 dark:text-slate-400">
              <span className="text-5xl block mb-2">👗</span>
              <p className="text-xs font-bold text-slate-900 dark:text-white">{title}</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">لا توجد صورة مسجلة لهذا الموديل في الكتالوج</p>
            </div>
          )}
        </div>

        {/* Footer info */}
        {product && (
          <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <span className="text-fuchsia-700 dark:text-pink-300 font-bold">الفئة المستهدفة:</span>
              <span className="bg-rose-50 dark:bg-pink-950/60 text-fuchsia-700 dark:text-pink-300 px-2.5 py-0.5 rounded-full font-bold text-[11px]">
                {product.target_segment === 'women_adults' ? 'نسائي / كبار' : 'أطفال وأميرات'}
              </span>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="lp-brand-cta no-lift h-8 px-4 rounded-full font-bold text-xs transition cursor-pointer"
            >
              إغلاق المعاينة
            </button>
          </div>
        )}
      </div>
    </AppModal>
  );
}

export default ModelImageModal;
