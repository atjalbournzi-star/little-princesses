import React from 'react';

export function DashboardCharts({
  trendMode = 'daily', setTrendMode = () => {}, hoveredPoint = null, setHoveredPoint = () => {},
  svgCoordinates = { path: '', area: '', dots: [] }, chartWidth = 600, chartHeight = 120, chartPadding = 18,
  totalSales = 0, avgOrderValue = 0, filteredOrdersCount = 0, atelierStages = {}, currency,
  fmt = (n) => String(n), setActiveTab = () => {}
}) {
  const stageItems = [
    { name: '1. القص والتحضير', count: atelierStages.cutting || 0, dot: 'bg-amber-500' },
    { name: '2. الخياطة والتجميع', count: atelierStages.tailoring || 0, dot: 'bg-rose-500' },
    { name: '3. التطريز والتشطيب', count: atelierStages.embroidery || 0, dot: 'bg-purple-500' },
    { name: '4. فحص الجودة (QA)', count: atelierStages.qualityCheck || 0, dot: 'bg-sky-500' },
    { name: '5. جاهز للتسليم', count: atelierStages.readyToDeliver || 0, dot: 'bg-emerald-500' },
  ];

  return (
    <div className="lp-crm-portal-card bg-white dark:bg-slate-900 rounded-[24px] border border-slate-200 dark:border-slate-800 p-3.5 shadow-xs flex flex-col justify-between gap-3 min-h-[340px] lg:h-[385px] select-none">
      <div className="flex flex-col justify-between flex-1 min-h-0">
        <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800 shrink-0">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-rose-600" />
            <h3 className="font-extrabold text-[12.5px] text-slate-900 dark:text-white">منحنى المبيعات</h3>
          </div>
          <div className="flex items-center gap-0.5 bg-slate-100 dark:bg-slate-800/90 p-0.5 rounded-full border border-slate-200 dark:border-slate-700 shrink-0">
            {[{ id: 'daily', l: 'اليومي' }, { id: 'cumulative', l: 'التراكمي' }].map((m) => (
              <button key={m.id} type="button" onClick={() => setTrendMode(m.id)} className={`h-6 px-2.5 rounded-full text-[10px] font-bold transition cursor-pointer border ${trendMode === m.id ? 'lp-brand-active bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-800/70 shadow-2xs' : 'border-transparent text-slate-600 dark:text-slate-300'}`}>
                {m.l}
              </button>
            ))}
          </div>
        </div>

        <div className="relative w-full flex-1 overflow-hidden my-1">
          <svg viewBox={`0 0 ${chartWidth} ${chartHeight}`} className="w-full h-full overflow-visible">
            <defs>
              <linearGradient id="salesGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#B0005A" stopOpacity="0.32" /><stop offset="100%" stopColor="#8F2A87" stopOpacity="0.0" /></linearGradient>
              <linearGradient id="strokeGrad" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stopColor="#B0005A" /><stop offset="100%" stopColor="#8F2A87" /></linearGradient>
            </defs>
            <line x1={chartPadding} y1={chartPadding} x2={chartWidth - chartPadding} y2={chartPadding} stroke="#94A3B8" strokeDasharray="3 3" opacity="0.28" />
            <line x1={chartPadding} y1={chartHeight / 2} x2={chartWidth - chartPadding} y2={chartHeight / 2} stroke="#94A3B8" strokeDasharray="3 3" opacity="0.28" />
            {svgCoordinates.area && <path d={svgCoordinates.area} fill="url(#salesGrad)" />}
            {svgCoordinates.path && <path d={svgCoordinates.path} fill="none" stroke="url(#strokeGrad)" strokeWidth="2.5" strokeLinecap="round" />}
            {svgCoordinates.dots && svgCoordinates.dots.map((dot, i) => (
              <circle key={i} cx={dot.x} cy={dot.y} r={hoveredPoint === i ? "5" : "2.8"} fill={hoveredPoint === i ? "#B0005A" : "#FFFFFF"} stroke="#8F2A87" strokeWidth="1.6" className="transition-all cursor-pointer" onMouseEnter={() => setHoveredPoint(i)} onMouseLeave={() => setHoveredPoint(null)} />
            ))}
          </svg>
          {hoveredPoint !== null && svgCoordinates.dots?.[hoveredPoint] && (
            <div className="absolute bg-slate-900 text-white px-2.5 py-1 rounded-full border border-slate-700 shadow text-[10px] pointer-events-none transform -translate-x-1/2 -translate-y-full z-10 font-mono" style={{ left: `${(svgCoordinates.dots[hoveredPoint].x / chartWidth) * 100}%`, top: `${(svgCoordinates.dots[hoveredPoint].y / chartHeight) * 100 - 8}%` }}>
              <span className="font-bold text-pink-300">{svgCoordinates.dots[hoveredPoint].label}: </span><span>{fmt(svgCoordinates.dots[hoveredPoint].val)}</span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between text-[10.5px] px-3 py-1.5 rounded-xl bg-slate-50 dark:bg-slate-950/70 border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 font-mono shrink-0">
          <span>المبيعات: <strong className="text-slate-900 dark:text-white">{fmt(totalSales)}</strong></span>
          <span>المتوسط: <strong className="text-rose-700 dark:text-pink-300">{fmt(avgOrderValue)}</strong></span>
          <span>الأوامر: <strong className="text-slate-900 dark:text-white">{filteredOrdersCount}</strong></span>
        </div>
      </div>

      <div className="pt-2.5 border-t border-slate-200 dark:border-slate-800 shrink-0">
        <div className="flex items-center justify-between mb-2">
          <div onClick={() => setActiveTab('factory')} className="flex items-center gap-1.5 cursor-pointer group" title="خطوط الإنتاج">
            <span className="w-1.5 h-1.5 rounded-full bg-rose-600" />
            <h4 className="font-extrabold text-[11px] text-slate-900 dark:text-white group-hover:text-rose-700 dark:group-hover:text-pink-300 transition">مراحل خط الإنتاج (5 مراحل)</h4>
          </div>
          <div className="flex items-center gap-1 text-[9.5px] font-mono">
            <span className="text-rose-700 dark:text-pink-300 font-bold bg-rose-50 dark:bg-pink-950/60 px-2 py-0.5 rounded-full border border-rose-200 dark:border-pink-800/60">{atelierStages.completionRate || 0}% إنجاز</span>
            <span className="text-slate-700 dark:text-slate-300 font-bold bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded-full border border-slate-200 dark:border-slate-700">OTIF: <span className="ltr-num">{atelierStages.onTimeRate ?? 0}%</span></span>
          </div>
        </div>
        <div className="space-y-1">
          {stageItems.map((s) => (
            <div key={s.name} onClick={() => setActiveTab('factory')} className="h-7.5 px-2.5 rounded-xl bg-slate-50/90 dark:bg-slate-950/60 border border-slate-200/80 dark:border-slate-800 flex items-center justify-between hover:border-rose-300 dark:hover:border-pink-700/60 cursor-pointer transition group text-[11px]">
              <div className="flex items-center gap-2 min-w-0">
                <span className={`w-2 h-2 rounded-full shrink-0 ${s.dot}`} />
                <span className="text-slate-800 dark:text-slate-200 group-hover:text-rose-700 dark:group-hover:text-pink-300 truncate font-semibold">{s.name}</span>
              </div>
              <span className="font-mono font-bold text-slate-900 dark:text-white px-2 py-0.2 bg-white dark:bg-slate-900 rounded-full border border-slate-200 dark:border-slate-700 text-[10px] shrink-0 tabular-nums">{s.count} وحدة</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
export const RevenueCurve = DashboardCharts;
export const ProductionStages = DashboardCharts;
export default DashboardCharts;
