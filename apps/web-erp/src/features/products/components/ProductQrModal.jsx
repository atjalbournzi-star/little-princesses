import React from 'react';
import { BrandService } from '../../../services/brandService.js';
import { printWindowNow } from '../../../utils/printUtils.js';

// src/features/products/components/ProductQrModal.jsx
// نافذة عرض وتوليد وطباعة رمز QR وتكت الفستان للموديلات المعتمدة

export function ProductQrModal({ product, isOpen, onClose, showToast }) {
  if (!isOpen || !product) return null;

  const sku = product.sku || product.barcode || `PRD-${product.id}`;
  const name = product.name || product.model_name || "فستان أميرات";
  const cat = product.category || "فساتين سهرة";
  const price = product.sell_price || product.base_price || 0;
  const curr = product.currency || "YER ﷼";
  const segment = product.target_segment || "kids";

  const segLabel = segment === "women_adults" ? "نسائي وكبار" : (segment === "custom_free" ? "تفصيل حر" : "أطفال");
  const qrData = JSON.stringify({ sku, name, cat, price, curr, id: product.id });
  const qrUrl = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${encodeURIComponent(qrData)}`;
  const barcodeUrl = `https://barcodeapi.org/api/128/${encodeURIComponent(sku)}`;

  const onPrintQr = printWindowNow;

  const handleCopy = () => {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(sku);
      if (showToast) showToast(`تم نسخ الكود: ${sku} 📋`);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/75 backdrop-blur-xs animate-fadeIn" dir="rtl">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-700 shadow-2xl w-full max-w-md overflow-hidden text-right">
        {/* رأس النافذة */}
        <div className="lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold">
              🏷️
            </span>
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                بطاقة الموديل ورمز المسح (QR & Barcode)
              </h3>
              <span className="text-[11px] text-slate-500 dark:text-slate-400">
                طباعة تكت الفستان وفاتورة العميل
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs cursor-pointer"
          >
            ✕
          </button>
        </div>

        {/* جسم التكت القابل للطباعة */}
        <div className="p-5 flex flex-col items-center justify-center text-center space-y-4">
          <div
            id="printable-product-tag"
            className="w-full bg-white dark:bg-slate-900 border-2 border-dashed border-fuchsia-300 dark:border-purple-700/50 p-4 rounded-2xl shadow-xs space-y-3"
          >
            <div className="border-b border-dashed border-slate-200 dark:border-slate-800 pb-2">
              <span className="text-[11px] font-bold text-fuchsia-700 dark:text-purple-300 block">
                👑 {(BrandService && BrandService.getProfile().name) || 'نظام الإدارة المتكامل'}
              </span>
              <span className="text-[10px] text-slate-500 dark:text-slate-400">
                {(BrandService && BrandService.getProfile().shortName) || 'ERP Master'}
              </span>
            </div>

            <div>
              <h4 className="text-sm font-bold text-slate-900 dark:text-slate-100">{name}</h4>
              <div className="flex items-center justify-center gap-2 mt-1">
                <span className="text-[10.5px] px-2 py-0.5 rounded-md bg-rose-50 dark:bg-purple-950/60 text-fuchsia-700 dark:text-purple-300 font-semibold">
                  {cat}
                </span>
                <span className="text-[10.5px] px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-300 font-medium">
                  {segLabel}
                </span>
              </div>
            </div>

            {/* صورة رمز QR التلقائي */}
            <div className="flex justify-center p-2 bg-white rounded-xl border border-slate-100 dark:border-slate-800 shadow-2xs max-w-[170px] mx-auto">
              <img
                src={qrUrl}
                alt={`QR ${sku}`}
                className="w-36 h-36 object-contain"
                onError={(e) => {
                  e.target.style.display = 'none';
                }}
              />
            </div>

            {/* صورة الباركود وكود الصنف */}
            <div className="space-y-1">
              <div className="h-9 flex items-center justify-center overflow-hidden">
                <img
                  src={barcodeUrl}
                  alt={`Barcode ${sku}`}
                  className="h-full max-w-[200px] object-contain"
                  onError={(e) => {
                    e.target.style.display = 'none';
                  }}
                />
              </div>
              <div className="font-mono text-xs font-bold text-slate-900 dark:text-slate-200 tracking-wider">
                {sku}
              </div>
            </div>

            {/* السعر المعتمد */}
            <div className="pt-2 border-t border-dashed border-slate-200 dark:border-slate-800 flex justify-between items-center text-xs font-bold">
              <span className="text-slate-500 dark:text-slate-400">سعر البيع:</span>
              <span className="text-teal-700 dark:text-cyan-400 font-mono text-sm">
                {(parseFloat(price) || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} {curr}
              </span>
            </div>
          </div>
        </div>

        {/* أزرار الإجراءات */}
        <div className="lp-crm-portal-footer px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={handleCopy}
            className="lp-crm-btn-secondary no-lift h-8 px-3.5 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-700 dark:text-slate-200 transition cursor-pointer flex items-center gap-1.5"
          >
            <span>📋</span>
            <span>نسخ الكود</span>
          </button>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="lp-crm-btn-secondary no-lift h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-700 dark:text-slate-200 transition cursor-pointer"
            >
              إغلاق
            </button>
            <button
              type="button"
              onClick={onPrintQr}
              className="lp-brand-cta no-lift h-8 px-4 rounded-full text-xs font-bold transition shadow-xs cursor-pointer flex items-center gap-1.5"
            >
              <span>🖨️</span>
              <span>طباعة التكت</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default ProductQrModal;
