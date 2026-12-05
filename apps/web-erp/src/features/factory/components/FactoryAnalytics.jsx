import React from 'react';
import { ModelCostTable } from './ModelCostTable.jsx';
import KpiCard from '../../../components/ui/KpiCard';

/**
 * FactoryAnalytics - لوحة تحليلات تكاليف الموديلات ومؤشرات أداء الفنيين
 */
export function FactoryAnalytics({
  loadingAnalytics = false,
  analyticsData = null,
  factory = [],
  fetchFactoryAnalytics
}) {
  const SafeModelCostTable = typeof ModelCostTable !== 'undefined' ? ModelCostTable : (ModelCostTable || null);

  if (loadingAnalytics && !analyticsData) {
    return (
      <div className="space-y-2.5 animate-fadeIn">
        <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 p-12 text-center shadow-xs">
          <div className="text-4xl animate-spin mb-3">🔄</div>
          <p className="text-sm font-bold text-slate-900 dark:text-white">جاري جلب واحتساب تحليلات التكاليف وهوامش الربح من سوبابيز...</p>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">يتم الآن تحليل استهلاك الأقمشة وأجور مراحل الفنيين ومقارنتها بأسعار البيع</p>
        </div>
      </div>
    );
  }

  const completedCount = factory.filter(f => f.progress >= 100 || f.stage === 'جاهز للتسليم 📦' || f.stage === 'تم التسليم ✅').length;
  const inProgressCount = factory.filter(f => f.progress < 100 && f.stage !== 'جاهز للتسليم 📦' && f.stage !== 'تم التسليم ✅').length;
  const totalPieces = factory.reduce((s, f) => s + (parseInt(f.quantity || 1, 10)), 0);
  const totalFabric = factory.reduce((s, f) => s + (parseFloat(f.cut_meters || 0)), 0);
  const stockReceivedCount = factory.filter(f => f.stock_received).length;

  return (
    <div className="space-y-2.5 animate-fadeIn">
      {/* ── 4 بطاقات إحصائيات مالية وإنتاجية شاملة ── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        {/* 1. أوامر الإنتاج */}
        <KpiCard
          variant="detailed"
          label="إجمالي أوامر الإنتاج"
          icon="📋"
          iconClassName="bg-rose-50 dark:bg-pink-950/60 text-fuchsia-700 dark:text-pink-300"
          tone="fuchsia"
          value={analyticsData?.atelier_stats?.total_orders || factory.length}
          unit="أمر"
          footerClassName="flex items-center gap-2"
          footer={
            <>
              <span className="text-emerald-700 dark:text-emerald-300 font-bold bg-emerald-50 dark:bg-emerald-950/50 px-2 py-0.5 rounded">
                ✅ {analyticsData?.atelier_stats?.completed_orders || completedCount} مكتمل
              </span>
              <span className="text-amber-700 dark:text-amber-300 font-bold bg-amber-50 dark:bg-amber-950/50 px-2 py-0.5 rounded">
                ⏳ {analyticsData?.atelier_stats?.in_progress_orders || inProgressCount} قيد التشغيل
              </span>
            </>
          }
        />

        {/* 2. القطع المنتجة */}
        <KpiCard
          variant="detailed"
          label="إجمالي الفساتين المنتجة"
          icon="👗"
          iconClassName="bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400"
          tone="teal"
          value={(analyticsData?.atelier_stats?.total_pieces || totalPieces).toLocaleString()}
          unit="فستان فاخر"
          footer={
            <>
              <span>التوريد المخزني:</span>
              <span className="font-bold text-emerald-700 dark:text-emerald-400 font-mono">{stockReceivedCount} أمر مورّد</span>
            </>
          }
        />

        {/* 3. استهلاك الأقمشة */}
        <KpiCard
          variant="detailed"
          label="استهلاك خامات الأقمشة"
          icon="✂️"
          iconClassName="bg-purple-50 dark:bg-purple-950/50 text-purple-700 dark:text-purple-300"
          tone="purple"
          value={parseFloat(analyticsData?.atelier_stats?.total_fabric_meters || totalFabric).toFixed(1)}
          unit="متر قماش مقصوص"
          footer={
            <>
              <span>المتوسط للفستان:</span>
              <span className="font-bold text-purple-700 dark:text-purple-300 font-mono">2.8 متر/فستان</span>
            </>
          }
        />

        {/* 4. أجور مراحل الفنيين */}
        <KpiCard
          variant="detailed"
          label="إجمالي مستحقات الفنيين"
          icon="💰"
          iconClassName="bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300"
          tone="amberBright"
          value={parseFloat(analyticsData?.atelier_stats?.total_labor_wages || 0).toLocaleString()}
          unit="ر.ي"
          footer={
            <>
              <span>مراحل العمل:</span>
              <span className="font-bold text-fuchsia-700 dark:text-pink-300">قص + خياطة + تطريز + تشطيب</span>
            </>
          }
        />
      </div>

      {/* ── جدول تكاليف الموديلات وهوامش الربحية ── */}
      {SafeModelCostTable && (
        <SafeModelCostTable
          modelsCosting={analyticsData?.models_costing || []}
          onRefresh={fetchFactoryAnalytics}
        />
      )}

      {/* ── بطاقات تقييم أداء الفنيين والحرفيين (Craftsmen Scorecards & KPIs) ── */}
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden p-4 space-y-3">
        <div className="flex items-center gap-2 pb-3 border-b border-slate-200 dark:border-slate-800">
          <span className="text-xl">⭐</span>
          <div>
            <h3 className="font-bold text-sm text-slate-900 dark:text-white">بطاقات تقييم أداء الفنيين والحرفيين (Craftsmen Scorecards)</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">معدل الإنجاز وجودة التنفيذ ومستحقات الأجور المسجلة لكل فني</p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {(analyticsData?.technicians_kpi || []).map((tech, idx) => (
            <div key={tech.id || idx} className="lp-crm-section-box p-3.5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-[#0B132B]/70 hover:border-fuchsia-400 dark:hover:border-pink-600 transition shadow-2xs space-y-2.5">
              <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
                <div className="flex items-center gap-2.5">
                  <div className="lp-mini-medallion w-9 h-9 rounded-full flex items-center justify-center font-bold text-sm">
                    {tech.name?.charAt(0) || 'ف'}
                  </div>
                  <div>
                    <h4 className="font-bold text-xs text-slate-900 dark:text-white">{tech.name}</h4>
                    <span className="text-[10px] text-slate-500 dark:text-slate-400">{tech.role || 'فني خياطة وتشغيل'}</span>
                  </div>
                </div>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60">
                  {tech.on_time_rate || '100%'} التزام
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-2 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 text-center">
                  <span className="text-[10px] text-slate-500 dark:text-slate-400 block">المهام المنجزة</span>
                  <span className="font-mono font-bold text-fuchsia-700 dark:text-pink-300 text-sm mt-0.5 block">{tech.completed_tasks} من {tech.tasks_assigned}</span>
                </div>
                <div className="p-2 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 text-center">
                  <span className="text-[10px] text-slate-500 dark:text-slate-400 block">تقييم الجودة</span>
                  <span className="font-mono font-bold text-amber-500 text-sm mt-0.5 block">★ {tech.avg_quality}</span>
                </div>
              </div>

              <div className="p-2.5 bg-rose-50/70 dark:bg-pink-950/30 rounded-xl border border-rose-200 dark:border-pink-800/50 flex items-center justify-between text-xs">
                <span className="text-fuchsia-700 dark:text-pink-300 font-semibold">إجمالي مستحقات الأجور:</span>
                <span className="font-mono font-black text-fuchsia-700 dark:text-pink-300">{tech.total_earnings?.toLocaleString()} ر.ي</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default FactoryAnalytics;
