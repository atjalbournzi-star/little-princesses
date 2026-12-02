import React from 'react';

// src/features/feedback/components/FeedbackExecutiveTab.jsx
// تبويب الذكاء التنفيذي وأعلى الموديلات موثوقية وتفكيك COPQ

export function FeedbackExecutiveTab({
  productQualityProfiles = [],
  metrics,
  currencyDisplay
}) {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* أفضل الموديلات جودة ومبيعات */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-xs space-y-4">
          <h3 className="font-bold text-sm text-slate-900 dark:text-slate-100 flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
            <span>📊 الموديلات الأكثر مبيعاً وأعلى موثوقية</span>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">Real Sales & Quality</span>
          </h3>

          {productQualityProfiles.length === 0 ? (
            <div className="text-center py-10 text-slate-500 dark:text-slate-400 text-xs font-medium">
              لا توجد مبيعات أو منتجات مسجلة حالياً 👗
            </div>
          ) : (
            <div className="space-y-3">
              {productQualityProfiles.slice(0, 4).map(p => (
                <div key={p.id} className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 flex items-center justify-between">
                  <div>
                    <div className="font-bold text-xs text-slate-900 dark:text-slate-100">{p.name}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 tabular-nums">
                      المبيعات: {p.totalSold} قطع • التقييم: {p.avgRating}
                    </div>
                  </div>
                  <div className="text-left">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold font-mono tabular-nums" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
                        {p.qualityScore !== null ? `${p.qualityScore}/100` : '--'}
                      </span>
                      <span className="text-[10px] bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 px-2 py-0.5 rounded font-bold">{p.trend}</span>
                    </div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5 tabular-nums">عينة: {p.sampleSize} حالة ({p.confidence})</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* تفكيك تكلفة الجودة COPQ */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-xs space-y-4">
          <h3 className="font-bold text-sm text-slate-900 dark:text-slate-100 flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
            <span>💸 تفكيك التكلفة المالية للجودة الرديئة (COPQ Breakdown)</span>
            <span className="text-[11px] text-slate-500 dark:text-slate-400">Financial Losses</span>
          </h3>

          <div className="grid grid-cols-2 gap-4">
            <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 text-center">
              <span className="text-xs text-slate-500 dark:text-slate-400 block">تكلفة إعادة العمل والإصلاح</span>
              <div className="text-lg font-bold font-mono tabular-nums text-rose-600 dark:text-rose-400 mt-1" dir="ltr">
                {(metrics?.reworkCost || 0).toLocaleString('en-US')} {currencyDisplay}
              </div>
            </div>
            <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 text-center">
              <span className="text-xs text-slate-500 dark:text-slate-400 block">تكلفة هدر الأقمشة والخامات</span>
              <div className="text-lg font-bold font-mono tabular-nums mt-1" dir="ltr" style={{ color: 'var(--lp-ws-medallion-fg)' }}>
                {(metrics?.wasteCost || 0).toLocaleString('en-US')} {currencyDisplay}
              </div>
            </div>
            <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 text-center">
              <span className="text-xs text-slate-500 dark:text-slate-400 block">مبالغ المرتجعات والتعويضات</span>
              <div className="text-lg font-bold font-mono tabular-nums text-amber-600 dark:text-amber-400 mt-1" dir="ltr">
                {(metrics?.returnCost || 0).toLocaleString('en-US')} {currencyDisplay}
              </div>
            </div>
            <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 text-center">
              <span className="text-xs text-slate-500 dark:text-slate-400 block">مصاريف صيانة الورشة المقيدة</span>
              <div className="text-lg font-bold font-mono tabular-nums text-sky-600 dark:text-sky-400 mt-1" dir="ltr">
                {(metrics?.directMaintenance || 0).toLocaleString('en-US')} {currencyDisplay}
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}

export default FeedbackExecutiveTab;
