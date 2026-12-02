import React from 'react';
import { CurrencyService } from '../../../services/currencyService.js';

// src/features/inventory/components/InventoryHeader.jsx
// ترويسة المخزون: شبكة المحاور الأربعة المصقولة بأيقونات دائرية متناغمة وشريط المؤشرات الإحصائية

function PillarIcon({ type }) {
  if (type === 'dress') {
    return (
      <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" d="M9 4l3 2 3-2 2 4-2.5 2.5L17 20H7l2.5-9.5L7 8l2-4z" />
      </svg>
    );
  }
  if (type === 'fabric') {
    return (
      <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
      </svg>
    );
  }
  if (type === 'warehouse') {
    return (
      <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
      </svg>
    );
  }
  return (
    <svg className="w-4.5 h-4.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
    </svg>
  );
}

export function InventoryHeader({
  stats = {},
  onOpenAdd,
  onOpenAddReadyProduct,
  onOpenManageWarehouses,
  onOpenOpsHub,
  onOpenTransfer,
}) {
  const activeDef = CurrencyService.getActiveCurrencyDef(stats.activeCurrDef || stats.currencyDisplay);
  const currencyDisplay = activeDef.code || (stats.currencyDisplay || '').trim();
  const isBaseCurrency = stats.isBaseCurrency ?? (currencyDisplay === CurrencyService.BASE_CURRENCY);

  const pillars = [
    {
      id: 'add-ready',
      icon: 'dress',
      title: 'إضافة فستان / منتج جاهز',
      subtitle: 'موديل جاهز بمصفوفة المقاسات والباركود',
      onClick: onOpenAddReadyProduct,
      visible: Boolean(onOpenAddReadyProduct),
    },
    {
      id: 'add-raw',
      icon: 'fabric',
      title: 'إضافة خامة / قماش',
      subtitle: 'توريد أقمشة وبطانات وكلف وإكسسوارات',
      onClick: onOpenAdd,
      visible: Boolean(onOpenAdd),
    },
    {
      id: 'manage-warehouses',
      icon: 'warehouse',
      title: 'إدارة المستودعات',
      subtitle: 'ضبط المستودعات والفروع وإنشاء مستودع جديد',
      onClick: onOpenManageWarehouses,
      visible: Boolean(onOpenManageWarehouses),
    },
    {
      id: 'ops-hub',
      icon: 'ops',
      title: 'المناقلات والتسويات',
      subtitle: 'مناقلة مخزنية بين الفروع وتسوية الحوكمة',
      onClick: onOpenOpsHub || onOpenTransfer,
      visible: Boolean(onOpenOpsHub || onOpenTransfer),
    },
  ].filter((p) => p.visible);

  const kpis = [
    {
      id: 'total-items',
      label: 'إجمالي الأصناف',
      value: (stats.totalItems || 0).toLocaleString('en-US'),
      unit: 'صنف',
      tone: 'var(--lp-ws-text)',
    },
    {
      id: 'fabrics-meters',
      label: 'أمتار الخامات والأقمشة',
      value: (stats.totalFabricsMeters || 0).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }),
      unit: 'متر',
      tone: 'var(--lp-ws-medallion-fg)',
    },
    {
      id: 'ready-dresses',
      label: 'فساتين ومنتجات تامة',
      value: (stats.totalReadyDresses || 0).toLocaleString('en-US'),
      unit: 'قطعة',
      tone: 'var(--lp-ws-medallion-fg)',
    },
    {
      id: 'total-value',
      label: 'إجمالي قيمة المخزون',
      value: `${(stats.totalInventoryValue || 0).toLocaleString('en-US', { minimumFractionDigits: isBaseCurrency ? 0 : 2, maximumFractionDigits: 2 })} ${currencyDisplay}`,
      unit: '',
      tone: 'var(--lp-ws-success)',
      ltr: true,
    },
    {
      id: 'low-stock',
      label: 'تنبيهات نقص المخزون',
      value: (stats.lowStockCount || 0).toLocaleString('en-US'),
      unit: 'صنف',
      tone: (stats.lowStockCount || 0) > 0 ? 'var(--lp-ws-danger)' : 'var(--lp-ws-success)',
      spanTwoOnSm: true,
    },
  ];

  return (
    <div className="shrink-0 space-y-2 select-none text-right" dir="rtl">
      {/* 1. شبكة المحاور الأربعة المتناغمة بأيقونات دائرية */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {pillars.map((pillar) => (
          <button
            key={pillar.id}
            type="button"
            onClick={pillar.onClick}
            data-testid={`inv-pillar-${pillar.id}`}
            className="lp-inv-pillar-card group rounded-2xl px-3.5 py-2.5 flex items-center gap-3 text-right cursor-pointer min-w-0"
          >
            <div className="lp-mini-medallion w-10 h-10 shrink-0 flex items-center justify-center transition-all duration-200">
              <PillarIcon type={pillar.icon} />
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-xs font-extrabold truncate" style={{ color: 'var(--lp-ws-text)' }}>
                {pillar.title}
              </div>
              <div className="text-[11px] font-medium truncate mt-0.5" style={{ color: 'var(--lp-ws-text-muted)' }}>
                {pillar.subtitle}
              </div>
            </div>
          </button>
        ))}
      </div>

      {/* 2. شريط المؤشرات الإحصائية الخمس */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 shrink-0">
        {kpis.map((kpi) => (
          <div
            key={kpi.id}
            className={`py-1.5 px-3 rounded-xl border flex items-center justify-between gap-2 whitespace-nowrap cursor-default ${
              kpi.spanTwoOnSm ? 'col-span-2 sm:col-span-1' : ''
            }`}
            style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)', boxShadow: 'var(--lp-ws-card-shadow)' }}
          >
            <span className="text-[11px] font-medium truncate" style={{ color: 'var(--lp-ws-text-muted)' }}>
              {kpi.label}
            </span>
            <span
              dir={kpi.ltr ? 'ltr' : undefined}
              className="text-[11.5px] font-extrabold font-mono tracking-tight tabular-nums shrink-0"
              style={{ color: kpi.tone }}
            >
              {kpi.value}
              {kpi.unit && (
                <span className="text-[9.5px] font-semibold mr-1" style={{ color: 'var(--lp-ws-text-muted)' }}>
                  {kpi.unit}
                </span>
              )}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = InventoryHeader;
}

export default InventoryHeader;
