// fittingSla.js  Atelier Delivery & Fitting SLA Countdown Helper (Western Digits 0-9)

const SLA_STYLES = {
  overdue: 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-950/60 dark:text-rose-200 dark:border-rose-800',
  critical: 'bg-amber-100 text-amber-900 border-amber-300 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-800',
  warning: 'bg-sky-100 text-sky-800 border-sky-300 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-800',
  on_track: 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-200 dark:border-emerald-800',
  unscheduled: 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700',
};

export function computeFittingSla(deliveryDateStr, statusStr = '') {
  const st = String(statusStr || '').toLowerCase();
  if (st.includes('delivered') || st.includes('تم التسليم') || st.includes('cancel') || st.includes('ملغي')) {
    return { daysRemaining: null, urgency: 'on_track', label: 'مكتمل', badgeClass: SLA_STYLES.on_track };
  }
  const iso = String(deliveryDateStr || '').trim().slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    return { daysRemaining: null, urgency: 'unscheduled', label: 'موعد غير محدد', badgeClass: SLA_STYLES.unscheduled };
  }
  const today = new Date();
  const startDay = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  const [y, m, d] = iso.split('-').map(Number);
  const delta = Math.round((Date.UTC(y, m - 1, d) - startDay) / 86400000);
  const urgency = delta < 0 ? 'overdue' : delta <= 2 ? 'critical' : delta <= 5 ? 'warning' : 'on_track';
  const label = delta < 0
    ? `متأخر ${Math.abs(delta)} يوم`
    : delta === 0
      ? 'التسليم اليوم'
      : `متبقي ${delta} يوم`;
  return { daysRemaining: delta, urgency, label, badgeClass: SLA_STYLES[urgency] };
}
