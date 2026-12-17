// FittingSlaBadge.jsx  Compact Atelier Delivery SLA Countdown Indicator
import React from 'react';
import { computeFittingSla } from '../../features/orders/utils/fittingSla.js';

export function FittingSlaBadge({ deliveryDate, status = '', className = '' }) {
  const sla = computeFittingSla(deliveryDate, status);
  return (
    <span
      data-testid="fitting-sla-badge"
      data-sla-urgency={sla.urgency}
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-bold font-mono tabular-nums whitespace-nowrap ${sla.badgeClass} ${className}`}
      title={deliveryDate ? `موعد التسليم: ${String(deliveryDate).slice(0, 10)}` : 'غير محدد'}
    >
      <span>{sla.label}</span>
    </span>
  );
}

export default FittingSlaBadge;
