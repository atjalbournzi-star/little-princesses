import React from 'react';

const TONE_MAP = {
  default: 'lp-crm-kpi-value text-slate-900 dark:text-white',
  slate: 'lp-crm-kpi-value text-slate-900 dark:text-slate-100',
  sky: 'text-sky-700 dark:text-sky-400',
  skySoft: 'text-sky-600 dark:text-sky-400',
  emerald: 'text-emerald-700 dark:text-emerald-400',
  emeraldSoft: 'text-emerald-600 dark:text-emerald-400',
  emeraldTeal: 'text-emerald-700 dark:text-teal-400',
  rose: 'text-rose-600 dark:text-rose-400',
  roseDeep: 'text-rose-700 dark:text-rose-400',
  amber: 'text-amber-700 dark:text-amber-400',
  amberSoft: 'text-amber-600 dark:text-amber-400',
  amberBright: 'text-amber-700 dark:text-amber-300',
  pink: 'text-pink-600 dark:text-pink-400',
  fuchsia: 'text-fuchsia-700 dark:text-pink-300',
  teal: 'text-teal-700 dark:text-teal-400',
  purple: 'text-purple-700 dark:text-purple-300',
  medallion: '',
  custom: '',
};

const ACTIVE_CLS =
  'lp-crm-kpi-card-active ring-1 ring-fuchsia-500/40 dark:border-pink-500 dark:bg-pink-950/30';

const DEFAULT_CHIP_CLS =
  'lp-crm-kpi-chip px-2 py-0.5 rounded-full text-[10px] font-bold border bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 border-slate-200 dark:border-slate-700 shrink-0';

export default function KpiCard({
  variant = 'row',
  label,
  value,
  unit,
  icon,
  badge,
  chip,
  tone = 'default',
  ltr = false,
  active = false,
  onClick,
  footer,
  footerClassName = 'flex items-center justify-between',
  children,
  className = '',
  labelClassName = '',
  labelStyle,
  valueClassName = '',
  valueStyle,
  iconClassName = '',
  chipClassName = '',
  ...rest
}) {
  const Tag = onClick ? 'button' : 'div';
  const tagProps = onClick ? { type: 'button', onClick } : {};
  const resolvedValueStyle =
    tone === 'medallion'
      ? { color: 'var(--lp-ws-medallion-fg)', ...valueStyle }
      : valueStyle;
  const toneCls = TONE_MAP[tone] ?? TONE_MAP.default;

  if (variant === 'detailed') {
    return (
      <Tag
        {...tagProps}
        {...rest}
        className={`lp-crm-kpi-card bg-white dark:bg-[#111C38] rounded-[20px] border border-slate-200 dark:border-slate-800 p-4 shadow-xs ${active ? ACTIVE_CLS : ''} ${onClick ? 'cursor-pointer text-right' : ''} ${className}`.trim()}
      >
        <div className="flex items-center justify-between mb-3">
          <span className={`text-xs font-bold text-slate-500 dark:text-slate-400 ${labelClassName}`.trim()} style={labelStyle}>
            {label}
          </span>
          {icon && (
            <span className={`lp-crm-kpi-icon w-9 h-9 rounded-full flex items-center justify-center text-base font-bold ${iconClassName}`.trim()}>
              {icon}
            </span>
          )}
        </div>
        <div dir={ltr ? 'ltr' : undefined} className={`text-2xl font-black font-mono tabular-nums ${toneCls} ${valueClassName}`.trim()} style={resolvedValueStyle}>
          {value}
          {unit && <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 mr-1.5 font-sans">{unit}</span>}
        </div>
        {footer && (
          <div className={`mt-2 pt-2 border-t border-slate-200 dark:border-slate-800 text-[11px] text-slate-500 dark:text-slate-400 ${footerClassName}`.trim()}>
            {footer}
          </div>
        )}
      </Tag>
    );
  }

  const isCompact = variant === 'compact';
  const bgDark = className.includes('dark:bg-') ? '' : 'dark:bg-[#111C38]';
  const pxCls = /\bpx-/.test(className) ? '' : 'px-3.5';
  const pyCls = /\bpy-/.test(className) ? '' : (isCompact ? 'py-2' : 'py-2.5');
  const minHCls = className.includes('min-h-') ? '' : (isCompact ? 'min-h-[54px]' : 'min-h-[64px]');
  const baseCard = isCompact
    ? `lp-crm-kpi-card ${pyCls} ${pxCls} ${minHCls} rounded-[20px] bg-white ${bgDark} border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 whitespace-nowrap`
    : `lp-crm-kpi-card w-full text-right rounded-[20px] border border-slate-200 dark:border-slate-800 bg-white ${bgDark} ${pxCls} ${pyCls} ${minHCls} transition-all flex items-center justify-between gap-2 min-w-0`;

  const hasLabelSize = /\btext-/.test(labelClassName);
  const defaultLabelCls = isCompact
    ? `${hasLabelSize ? '' : 'text-[11px]'} font-medium text-slate-600 dark:text-slate-300`
    : `${hasLabelSize ? '' : 'text-xs'} font-bold text-slate-700 dark:text-slate-200 ${labelClassName.includes('whitespace-nowrap') ? '' : 'truncate'}`;

  const hasValSize = /\btext-/.test(valueClassName);
  const defaultValCls = isCompact
    ? `${hasValSize ? '' : 'text-[11px]'} font-bold font-mono tracking-tight tabular-nums shrink-0`
    : `${hasValSize ? '' : 'text-sm'} font-extrabold font-mono tabular-nums shrink-0`;

  const labelWrapCls = labelClassName.includes('whitespace-nowrap') ? 'shrink-0' : 'min-w-0';

  return (
    <Tag
      {...tagProps}
      {...rest}
      className={`${baseCard} ${onClick ? 'cursor-pointer' : ''} ${active ? ACTIVE_CLS : ''} ${className}`.trim()}
    >
      <div className={`flex items-center ${isCompact ? 'gap-1.5' : 'gap-2.5'} ${labelWrapCls}`}>
        {icon && (
          <span className={`lp-crm-kpi-icon w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${iconClassName}`.trim()}>
            {icon}
          </span>
        )}
        <span className={`${defaultLabelCls} ${labelClassName}`.trim()} style={labelStyle}>
          {label}
        </span>
        {badge}
      </div>
      {children !== undefined ? (
        children
      ) : (
        <div className="flex items-center gap-1.5 shrink-0">
          <span
            dir={ltr ? 'ltr' : undefined}
            className={`${defaultValCls} ${toneCls} ${valueClassName}`.trim()}
            style={resolvedValueStyle}
          >
            {value}
            {unit && <span className="text-[10px] text-slate-400 font-sans"> {unit}</span>}
          </span>
          {chip && <span className={`${DEFAULT_CHIP_CLS} ${chipClassName}`.trim()}>{chip}</span>}
        </div>
      )}
    </Tag>
  );
}
