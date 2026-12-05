import React from 'react';

const VARIANTS = {
  financial: {
    table: 'w-full text-[11.5px] text-right border-collapse',
    theadRow: 'h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800',
    th: 'px-3 py-2',
    tbody: 'divide-y divide-slate-200/70 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]',
    tr: 'h-8 hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors',
    td: 'px-3 py-1.5',
    emptyRow: 'text-center py-8 text-slate-500',
    emptyBlock: 'text-center py-10 text-slate-500 dark:text-slate-400 text-xs font-bold',
  },
  compact: {
    table: 'w-full text-[11px] text-right',
    theadRow: 'h-9 bg-slate-50/90 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 font-bold',
    th: 'px-2.5 py-1',
    tbody: 'divide-y divide-slate-200 dark:divide-slate-800/80 bg-white dark:bg-[#111C38]',
    tr: 'h-7.5 hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors',
    td: 'px-2.5 py-1',
    emptyRow: 'px-3 py-6 text-center text-slate-500 dark:text-slate-400 font-medium',
    emptyBlock: 'px-4 py-4 text-center text-[11px] text-slate-400 bg-white dark:bg-[#111C38]/90',
  },
  comfortable: {
    table: 'w-full text-right text-xs',
    theadRow: 'bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-300 font-semibold border-b border-slate-200 dark:border-slate-800',
    th: 'p-3',
    tbody: 'divide-y divide-slate-200 dark:divide-slate-800 bg-white dark:bg-slate-900',
    tr: 'hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors',
    td: 'p-3',
    emptyRow: 'p-10 text-center text-slate-500 dark:text-slate-400',
    emptyBlock: 'p-10 text-center text-slate-500 dark:text-slate-400 text-xs',
  },
};

const ALIGN_CLS = { right: 'text-right', center: 'text-center', left: 'text-left' };

const mergeCls = (base, override) => {
  if (!override) return base;
  let b = base;
  if (/\btext-(?:left|right|center)\b/.test(override)) b = b.replace(/\btext-(?:left|right|center)\b/g, '');
  if (/\btext-(?:xs|sm|base|\[[^\]]+\])/.test(override)) b = b.replace(/\btext-(?:xs|sm|base|\[[^\]]+\])/g, '');
  if (/\bh-\S+/.test(override)) b = b.replace(/\bh-\S+/g, '');
  if (/\bp-\S+/.test(override)) b = b.replace(/\bp[xy]?-\S+/g, '');
  else {
    if (/\bpx-\S+/.test(override)) b = b.replace(/\bpx-\S+/g, '');
    if (/\bpy-\S+/.test(override)) b = b.replace(/\bpy-\S+/g, '');
  }
  return `${b.replace(/\s+/g, ' ').trim()} ${override}`.trim();
};

export default function DataTable({
  columns = [],
  rows = [],
  rowKey,
  variant = 'financial',
  hideHeader = false,
  footer = null,
  emptyMessage = '',
  emptyMode = 'row',
  isLoading = false,
  wrapperClassName = '',
  tableClassName = '',
  theadRowClassName = '',
  tbodyClassName = '',
  rowClassName = '',
  emptyClassName = '',
}) {
  const v = VARIANTS[variant] || VARIANTS.financial;
  const safeRows = Array.isArray(rows) ? rows : [];
  const getKey = (row, idx) => {
    if (typeof rowKey === 'function') return rowKey(row, idx);
    if (typeof rowKey === 'string' && row && row[rowKey] !== undefined) return row[rowKey];
    return row?.id ?? idx;
  };
  const wrap = (node) => (wrapperClassName ? <div className={wrapperClassName}>{node}</div> : node);

  if (emptyMode === 'block' && !isLoading && safeRows.length === 0) {
    return wrap(<div className={emptyClassName || v.emptyBlock}>{emptyMessage}</div>);
  }

  const tableNode = (
    <table className={mergeCls(v.table, tableClassName)}>
      {!hideHeader && (
        <thead>
          <tr className={theadRowClassName || v.theadRow}>
            {columns.map((col, ci) => {
              const align = col.align || (col.numeric ? 'left' : '');
              const cls = [
                mergeCls(v.th, col.headerClassName || ''),
                ALIGN_CLS[align] || '',
                (col.mono || col.numeric) ? 'font-mono' : '',
                col.nowrap ? 'whitespace-nowrap' : '',
              ].filter(Boolean).join(' ');
              return <th key={col.key ?? ci} className={cls}>{col.header}</th>;
            })}
          </tr>
        </thead>
      )}
      <tbody className={tbodyClassName || v.tbody}>
        {safeRows.length === 0 && emptyMessage ? (
          <tr>
            <td colSpan={Math.max(1, columns.length)} className={emptyClassName || v.emptyRow}>
              {emptyMessage}
            </td>
          </tr>
        ) : (
          safeRows.map((row, idx) => {
            const trCls = (typeof rowClassName === 'function' ? rowClassName(row, idx) : rowClassName) || v.tr;
            return (
              <tr key={getKey(row, idx)} className={trCls}>
                {columns.map((col, ci) => {
                  const align = col.align || (col.numeric ? 'left' : '');
                  const dynCls = typeof col.cellClassName === 'function' ? col.cellClassName(row, idx) : (col.cellClassName || '');
                  const dynStyle = typeof col.cellStyle === 'function' ? col.cellStyle(row, idx) : col.cellStyle;
                  const cls = [
                    mergeCls(v.td, dynCls),
                    ALIGN_CLS[align] || '',
                    (col.mono || col.numeric) ? 'font-mono' : '',
                    (col.numeric || col.tabular) ? 'tabular-nums' : '',
                    col.nowrap ? 'whitespace-nowrap' : '',
                  ].filter(Boolean).join(' ');
                  const dir = col.dir !== undefined ? col.dir : (col.numeric ? 'ltr' : undefined);
                  const content = typeof col.render === 'function' ? col.render(row, idx) : row?.[col.key];
                  return <td key={col.key ?? ci} dir={dir} className={cls} style={dynStyle}>{content}</td>;
                })}
              </tr>
            );
          })
        )}
      </tbody>
      {footer && <tfoot>{footer}</tfoot>}
    </table>
  );

  return wrap(tableNode);
}
