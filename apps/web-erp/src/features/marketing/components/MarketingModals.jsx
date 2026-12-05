import React from 'react';
import { marketingAPI } from '../../../services/api/marketingApi.js';
import AppModal from '../../../components/ui/AppModal';

// src/features/marketing/components/MarketingModals.jsx
// ====================================================================
// Component: MarketingModals — نوافذ التصدير + تحليل المحادثة + تفاصيل المنتج
// ====================================================================

export function MarketingModals({
  showExportModal, setShowExportModal,
  selectedCustomerDetail, setSelectedCustomerDetail,
  selectedProductDetail, setSelectedProductDetail,
  showToast, currLabel
}) {
  return (
    <>
      {/* ── مودال تصدير التقارير ── */}
      {showExportModal && (
        <AppModal onClose={() => setShowExportModal(false)} variant="card" size="md" title="تصدير التقارير التسويقية" panelClassName="p-5 space-y-3">
            <p className="text-[11px] text-slate-600 dark:text-slate-300">اختر صيغة التصدير المطلوبة مع الحفاظ على دقة الأرقام المحاسبية:</p>
            <div className="grid grid-cols-3 gap-2">
              {[
                { fmt: 'sheets', label: 'Google Sheets' },
                { fmt: 'excel', label: 'Excel (.xlsx)' },
                { fmt: 'pdf', label: 'PDF Report' }
              ].map(opt => (
                <button
                  key={opt.fmt}
                  onClick={async () => {
                    const res = await marketingAPI.exportReport(opt.fmt, 'executive');
                    if (showToast) showToast(res?.message || 'تم تجهيز التقرير بنجاح');
                    setShowExportModal(false);
                  }}
                  className="p-2.5 bg-slate-50 dark:bg-[#0F172A] border border-slate-200 dark:border-slate-800 rounded-lg text-center hover:bg-slate-100 dark:hover:bg-slate-800/80 transition cursor-pointer"
                >
                  <span className="text-[11px] font-bold text-slate-800 dark:text-white block">{opt.label}</span>
                </button>
              ))}
            </div>
        </AppModal>
      )}

      {/* ── مودال تحليل المحادثة (Customer Intelligence) ── */}
      {selectedCustomerDetail && (
        <AppModal onClose={() => setSelectedCustomerDetail(null)} variant="card" size="lg" title={`تحليل محادثة - ${selectedCustomerDetail.name}`} subtitle={`هاتف: ${selectedCustomerDetail.phone}`} panelClassName="p-5 space-y-3 max-h-[85vh] overflow-y-auto">
            <div className="space-y-2 text-xs">
              <div className="bg-indigo-500/10 p-2.5 rounded-lg border border-indigo-200 dark:border-indigo-800 space-y-1">
                <p className="font-bold text-indigo-700 dark:text-indigo-300 text-[11px]">درجة النية الحالية: {selectedCustomerDetail.intent_score}/100</p>
                <p className="text-slate-700 dark:text-slate-200 text-[10.5px]">{selectedCustomerDetail.notes}</p>
              </div>
              <div className="bg-emerald-500/10 p-2.5 rounded-lg border border-emerald-200 dark:border-emerald-800 space-y-1">
                <p className="font-bold text-emerald-700 dark:text-emerald-300 text-[11px]">الرد المقترح من AI:</p>
                <p className="text-slate-700 dark:text-slate-200 text-[10.5px] leading-relaxed">
                  {selectedCustomerDetail.suggested_reply || `أهلاً بك يا ${selectedCustomerDetail.name}! يسعدنا خدمتك وتلبية استفساراتك حول كافة منتجاتنا وخدماتنا المتميزة.`}
                </p>
              </div>
            </div>
            <button
              onClick={() => setSelectedCustomerDetail(null)}
              className="lp-brand-cta w-full h-8 rounded-full font-bold text-[11px] transition cursor-pointer"
            >إغلاق</button>
        </AppModal>
      )}

      {/* ── مودال تفاصيل المنتج ── */}
      {selectedProductDetail && (
        <AppModal onClose={() => setSelectedProductDetail(null)} variant="card" size="xl" title={`تفاصيل المنتج - ${selectedProductDetail.model_name}`} subtitle={`ROAS: ${selectedProductDetail.roas}x • الربح: ${selectedProductDetail.profit} ${currLabel}`} panelClassName="p-5 space-y-3 max-h-[85vh] overflow-y-auto">
            <div className="space-y-2 text-xs">
              <div className="bg-slate-50 dark:bg-[#0F172A] p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 space-y-1.5">
                <h4 className="font-bold text-slate-900 dark:text-white text-[11px]">تشخيص الذكاء الاصطناعي:</h4>
                <p className="text-slate-700 dark:text-slate-200 text-[10.5px]"><strong className="text-emerald-600 dark:text-emerald-400">سبب النجاح:</strong> {selectedProductDetail.ai_diagnosis?.why_success || 'دقة التطريز العالية والطلب في الموسم'}</p>
                <p className="text-slate-700 dark:text-slate-200 text-[10.5px]"><strong className="text-indigo-600 dark:text-indigo-400">تفضيلات العملاء:</strong> {selectedProductDetail.ai_diagnosis?.customer_likes || 'التصميم الملكي والفخامة'}</p>
                <p className="text-slate-700 dark:text-slate-200 text-[10.5px]"><strong className="text-rose-600 dark:text-rose-400">الاعتراض الرئيس:</strong> {selectedProductDetail.ai_diagnosis?.top_objections || 'السعر والتخوف من التوصيل'}</p>
              </div>
            </div>
            <button
              onClick={() => setSelectedProductDetail(null)}
              className="lp-brand-cta w-full h-8 rounded-full font-bold text-[11px] transition cursor-pointer"
            >إغلاق</button>
        </AppModal>
      )}
    </>
  );
}

export default MarketingModals;
