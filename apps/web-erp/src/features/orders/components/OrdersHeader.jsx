import React from 'react';
import { POSHeader } from './POSHeader.jsx';
import { CurrencyService } from '../../../services/currencyService.js';
import KpiCard from '../../../components/ui/KpiCard';

// src/features/orders/components/OrdersHeader.jsx
// هيدر موحّد ثابت لسجل الطلبات مطابق تماماً لشريط نقطة البيع + شريط مؤشرات مدمج

export function OrdersHeader({
  activeMode,
  setActiveMode,
  cartCount = 0,
  ordersCount = 0,
  onOpenScanDeliver,
  onOpenSizeExchange,
  isEditing,
  onCancelEdit,
  onOpenNewOrder,
  stats = {},
  currencyDisplay,
}) {
  const currCode = CurrencyService.getActiveCurrencyDef(currencyDisplay || stats.currencyDisplay).code || '';

  const kpis = [
    { id: 'orders', label: 'إجمالي الطلبات', val: `${Number(stats.totalOrders || 0).toLocaleString('en-US')} طلب`, tone: 'var(--lp-ws-text)' },
    { id: 'sales', label: 'إجمالي المبيعات', val: `${Number(stats.totalSales || 0).toLocaleString('en-US')} ${currCode}`, tone: 'var(--lp-ws-medallion-fg)', ltr: true },
    { id: 'paid', label: 'إجمالي المحصل', val: `${Number(stats.totalPaid || 0).toLocaleString('en-US')} ${currCode}`, tone: 'var(--lp-ws-success)', ltr: true },
    { id: 'pending', label: 'المستحقات المتبقية', val: `${Number(stats.pendingReceivables || 0).toLocaleString('en-US')} ${currCode}`, tone: 'var(--lp-ws-danger)', ltr: true },
  ];

  return (
    <div className="shrink-0 space-y-2.5 select-none" dir="rtl">
      <POSHeader
        activeMode={activeMode}
        setActiveMode={setActiveMode}
        cartCount={cartCount}
        ordersCount={ordersCount}
        onOpenScanDeliver={onOpenScanDeliver}
        onOpenSizeExchange={onOpenSizeExchange}
        onOpenNewOrder={onOpenNewOrder}
        isEditing={isEditing}
        onCancelEdit={onCancelEdit}
        stats={stats}
      />

      {activeMode === 'archive' && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
          {kpis.map((k) => (
            <KpiCard
              key={k.id}
              className="px-4 min-h-0"
              label={k.label}
              labelClassName="text-[11px] font-bold"
              labelStyle={{ color: 'var(--lp-ws-text-muted)' }}
              value={k.val}
              ltr={Boolean(k.ltr)}
              tone="custom"
              valueStyle={{ color: k.tone }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default OrdersHeader;
