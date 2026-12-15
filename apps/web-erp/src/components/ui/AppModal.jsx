import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';

const SIZE_MAP = {
  sm: 'max-w-sm',
  md: 'max-w-md',
  lg: 'max-w-lg',
  xl: 'max-w-xl',
  '2xl': 'max-w-2xl',
  '3xl': 'max-w-3xl',
  '4xl': 'max-w-4xl',
  full: 'max-w-full',
};

const BACKDROP_DEFAULT = {
  workspace: 'lp-ws-modal-backdrop backdrop-blur-xs p-4',
  ws: 'lp-ws-modal-backdrop backdrop-blur-sm p-4',
  portal: 'bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs p-4',
  card: 'bg-slate-900/50 dark:bg-slate-950/75 backdrop-blur-xs p-3 animate-fadeIn select-none',
  bare: '',
};

const PANEL_DEFAULT = {
  workspace: 'lp-ws-modal-card rounded-2xl',
  ws: 'relative lp-ws-modal-card rounded-2xl overflow-hidden flex flex-col',
  portal: 'lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden animate-fadeIn text-right',
  card: 'bg-white dark:bg-slate-900 rounded-[20px] shadow-xl border border-slate-200 dark:border-slate-800',
  bare: '',
};

export default function AppModal({
  isOpen = true,
  onClose,
  variant = 'workspace',
  size = 'lg',
  title,
  subtitle,
  subtitleClassName = '',
  icon,
  iconWrapClassName,
  header,
  headerActions,
  hideHeader = false,
  zIndexClass = 'z-50',
  dir = 'rtl',
  portal = false,
  closeOnBackdrop = true,
  closeOnEscape = true,
  closeIcon = '✕',
  backdropClassName = '',
  panelClassName = '',
  headerClassName = '',
  headerStyle,
  titleClassName = '',
  closeBtnClassName = '',
  backdropProps = {},
  children,
}) {
  useEffect(() => {
    if (!isOpen || !closeOnEscape || typeof onClose !== 'function') return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, closeOnEscape, onClose]);

  if (!isOpen) return null;

  const sizeCls = SIZE_MAP[size] || size;
  let filteredBackdrop = BACKDROP_DEFAULT[variant] ?? BACKDROP_DEFAULT.workspace;
  if (/(?:^|\s)(?:bg-|lp-ws-modal-backdrop)/.test(backdropClassName)) {
    filteredBackdrop = filteredBackdrop.replace(/\b(?:lp-ws-modal-backdrop|bg-\S+|dark:bg-\S+)\b/g, '');
  }
  if (/\bbackdrop-blur-/.test(backdropClassName)) {
    filteredBackdrop = filteredBackdrop.replace(/\bbackdrop-blur-\S+/g, '');
  }
  if (/\bp[xytrbl]?-\S+/.test(backdropClassName)) {
    filteredBackdrop = filteredBackdrop.replace(/\bp-\S+/g, '');
  }
  const alignCls = /\bitems-(?:start|end|center|stretch|baseline)\b/.test(backdropClassName) ? '' : 'items-center';
  const backdropCls = `fixed inset-0 ${zIndexClass} flex ${alignCls} justify-center ${filteredBackdrop} ${backdropClassName}`.replace(/\s+/g, ' ').trim();

  const handleBackdropClick = (e) => {
    if (backdropProps.onClick) backdropProps.onClick(e);
    if (closeOnBackdrop && typeof onClose === 'function' && e.target === e.currentTarget) {
      onClose();
    }
  };

  const renderHeader = () => {
    if (hideHeader) return null;
    if (header) return header;
    if (!title && !headerActions) return null;

    const hasTitleSize = /\btext-(?:xs|sm|base|lg|xl|\[)/.test(titleClassName);
    const hasTitleWeight = /\bfont-(?:normal|medium|semibold|bold|extrabold|black)\b/.test(titleClassName);

    if (variant === 'ws') {
      const wsPad = /\bp[xy]?-\S+/.test(headerClassName) ? '' : 'px-5 py-4';
      const wsTitleCls = `${hasTitleWeight ? '' : 'font-bold'} ${hasTitleSize ? '' : 'text-sm'} ${titleClassName}`.replace(/\s+/g, ' ').trim();
      return (
        <div className={`lp-ws-modal-header ${wsPad} flex items-center justify-between gap-3 shrink-0 ${headerClassName}`.replace(/\s+/g, ' ').trim()} style={headerStyle}>
          <div className="flex items-center gap-2.5 min-w-0">
            {icon && (
              <span className={iconWrapClassName || 'w-9 h-9 rounded-full lp-mini-medallion flex items-center justify-center shrink-0'}>
                {icon}
              </span>
            )}
            <div className="min-w-0">
              <h3 className={wsTitleCls}>{title}</h3>
              {subtitle && <p className={`text-[11px] opacity-85 ${subtitleClassName}`.trim()}>{subtitle}</p>}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {headerActions}
            {onClose && (
              <button type="button" onClick={onClose} aria-label="إغلاق" className={closeBtnClassName || 'no-lift w-8 h-8 rounded-full lp-radial-pill-btn flex items-center justify-center text-sm cursor-pointer leading-none'}>
                {closeIcon}
              </button>
            )}
          </div>
        </div>
      );
    }

    if (variant === 'portal') {
      return (
        <div className={`lp-crm-portal-header px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0 ${headerClassName}`.trim()} style={headerStyle}>
          <div className="flex items-center gap-2.5 min-w-0">
            {icon && (
              <span className={iconWrapClassName || 'lp-mini-medallion w-7 h-7 rounded-full flex items-center justify-center shrink-0'}>
                {icon}
              </span>
            )}
            <div className="min-w-0">
              <h3 className={`${hasTitleSize ? '' : 'text-sm'} ${hasTitleWeight ? '' : 'font-extrabold'} text-slate-900 dark:text-slate-100 ${titleClassName}`.replace(/\s+/g, ' ').trim()}>{title}</h3>
              {subtitle && <p className={`text-[11px] text-slate-500 dark:text-slate-400 ${subtitleClassName}`.trim()}>{subtitle}</p>}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {headerActions}
            {onClose && (
              <button type="button" onClick={onClose} aria-label="إغلاق" className={closeBtnClassName || 'lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs font-bold cursor-pointer'}>
                {closeIcon}
              </button>
            )}
          </div>
        </div>
      );
    }

    const isCard = variant === 'card';
    const basePb = /\bp[by]?-\S+/.test(headerClassName) ? '' : (isCard ? 'pb-2' : 'pb-2.5');
    const defaultHdr = `flex items-center justify-between border-b border-slate-200 dark:border-slate-800 ${basePb}`;
    const defaultTitle = `${hasTitleWeight ? '' : 'font-bold'} text-slate-900 dark:text-white ${hasTitleSize ? '' : (isCard ? 'text-xs' : 'text-sm')}`;
    const defaultClose = isCard
      ? 'text-slate-400 hover:text-slate-600 dark:hover:text-white font-bold text-sm cursor-pointer'
      : 'text-slate-400 hover:text-slate-700 dark:hover:text-white font-bold cursor-pointer';
    const subCls = subtitleClassName ? `font-mono ${subtitleClassName}` : 'text-[10px] text-slate-400 font-mono';

    return (
      <div className={`${defaultHdr} ${headerClassName}`.replace(/\s+/g, ' ').trim()} style={headerStyle}>
        <div className="min-w-0">
          <h3 className={`${defaultTitle} ${titleClassName}`.replace(/\s+/g, ' ').trim()}>{title}</h3>
          {subtitle && <p className={subCls}>{subtitle}</p>}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {headerActions}
          {onClose && (
            <button type="button" onClick={onClose} aria-label="إغلاق" className={closeBtnClassName || defaultClose}>
              {closeIcon}
            </button>
          )}
        </div>
      </div>
    );
  };

  let panelBase = PANEL_DEFAULT[variant] ?? PANEL_DEFAULT.workspace;
  if (/\brounded-/.test(panelClassName)) panelBase = panelBase.replace(/\brounded-\S+/g, '');
  if (/\bdark:bg-/.test(panelClassName)) panelBase = panelBase.replace(/\bdark:bg-\S+/g, '');
  if (/(?:^|\s)bg-/.test(panelClassName)) panelBase = panelBase.replace(/(?:^|\s)bg-\S+/g, '');
  if (/\boverflow-/.test(panelClassName)) panelBase = panelBase.replace(/\boverflow-\S+/g, '');
  const panelCls = `${panelBase} w-full ${sizeCls} ${panelClassName}`.replace(/\s+/g, ' ').trim();

  const modalNode = (
    <div {...backdropProps} dir={dir} className={backdropCls} onClick={handleBackdropClick}>
      {variant === 'bare' && !panelClassName ? children : (
        <div className={panelCls}>
          {renderHeader()}
          {children}
        </div>
      )}
    </div>
  );

  if (portal && typeof document !== 'undefined') {
    return createPortal(modalNode, document.body);
  }
  return modalNode;
}
