import React from 'react';

const VARIANTS = {
  financial: {
    table: 'w-full text-[11.5px] text-right border-collapse',
    thead: '',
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
    thead: '',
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
    thead: '',
    theadRow: 'bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-300 font-semibold border-b border-slate-200 dark:border-slate-800',
    th: 'p-3',
    tbody: 'divide-y divide-slate-200 dark:divide-slate-800 bg-white dark:bg-slate-900',
    tr: 'hover:bg-slate-50 dark:hover:bg-slate-800/40 transition-colors',
    td: 'p-3',
    emptyRow: 'p-10 text-center text-slate-500 dark:text-slate-400',
    emptyBlock: 'text-center py-12 text-slate-500 dark:text-slate-400 text-xs font-medium',
  },
  dense: {
    table: 'w-full table-fixed text-right border-collapse',
    thead: 'sticky top-0 z-10 bg-slate-50 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 shadow-xs',
    theadRow: 'h-7.5',
    th: 'h-7.5 py-1.5 px-2 text-[11px] font-bold text-slate-800 dark:text-slate-200 uppercase tracking-tight whitespace-nowrap overflow-hidden',
    tbody: 'divide-y divide-slate-200 dark:divide-slate-800/60 bg-white dark:bg-transparent',
    tr: 'h-8 border-b border-slate-200 dark:border-slate-800/60 hover:bg-slate-50 dark:hover:bg-slate-800/40 text-[11px] font-medium transition-colors',
    td: 'py-1.5 px-2',
    emptyRow: 'text-center py-8 text-slate-500',
    emptyBlock: 'text-center py-10 text-slate-500 dark:text-slate-400 text-xs font-medium',
  },
};

const ALIGN_CLS = { right: 'text-right', center: 'text-center', left: 'text-left' };

const mergeCls = (base, override) => {
  if (!override) return base;
  let b = base;
  if (/\btext-(?:left|right|center)\b/.test(override)) b = b.replace(/\btext-(?:left|right|center)\b/g, '');
  if (/\btext-(?:xs|sm|base|\[\d[^\]]*\])/.test(override)) b = b.replace(/\btext-(?:xs|sm|base|\[\d[^\]]*\])/g, '');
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
  dir,
  hideHeader = false,
  footer = null,
  emptyMessage = '',
  emptyMode = 'row',
  isLoading = false,
  loadingMessage = '',
  renderRow = null,
  renderExpandedRow = null,
  expandedRowClassName = '',
  wrapperClassName = '',
  tableClassName = '',
  theadClassName,
  theadRowClassName,
  thClassName,
  tbodyClassName,
  rowClassName,
  tdClassName,
  onRowClick,
  rowTitle,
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

  const resolvedThead = theadClassName !== undefined ? theadClassName : v.thead;
  const resolvedTheadRow = theadRowClassName !== undefined ? theadRowClassName : v.theadRow;
  const baseTh = thClassName !== undefined ? thClassName : v.th;
  const resolvedTbody = tbodyClassName !== undefined ? tbodyClassName : v.tbody;
  const baseTd = tdClassName !== undefined ? tdClassName : v.td;
  const colSpan = Math.max(1, columns.length);

  const tableNode = (
    <table dir={dir} className={mergeCls(v.table, tableClassName)}>
      {!hideHeader && (
        <thead className={resolvedThead || undefined}>
          <tr className={resolvedTheadRow || undefined}>
            {columns.map((col, ci) => {
              const align = col.align || (col.numeric ? 'left' : '');
              const cls = [
                mergeCls(baseTh, col.headerClassName || ''),
                ALIGN_CLS[align] || '',
                (col.mono || col.numeric) ? 'font-mono' : '',
                col.nowrap ? 'whitespace-nowrap' : '',
              ].filter(Boolean).join(' ');
              return <th key={col.key ?? ci} className={cls}>{col.header ?? col.label}</th>;
            })}
          </tr>
        </thead>
      )}
      <tbody className={resolvedTbody || undefined}>
        {isLoading && loadingMessage ? (
          <tr><td colSpan={colSpan} className={emptyClassName || v.emptyRow}>{loadingMessage}</td></tr>
        ) : safeRows.length === 0 && emptyMessage ? (
          <tr><td colSpan={colSpan} className={emptyClassName || v.emptyRow}>{emptyMessage}</td></tr>
        ) : (
          safeRows.map((row, idx) => {
            if (typeof renderRow === 'function') return renderRow(row, idx);
            const trCls = (typeof rowClassName === 'function' ? rowClassName(row, idx) : rowClassName) ?? v.tr;
            const trTitle = typeof rowTitle === 'function' ? rowTitle(row, idx) : rowTitle;
            const handleTrClick = typeof onRowClick === 'function' ? (e) => onRowClick(row, idx, e) : undefined;
            const expandedContent = typeof renderExpandedRow === 'function' ? renderExpandedRow(row, idx) : null;
            return (
              <React.Fragment key={getKey(row, idx)}>
                <tr onClick={handleTrClick} title={trTitle} className={trCls || undefined}>
                  {columns.map((col, ci) => {
                    const align = col.align || (col.numeric ? 'left' : '');
                    const dynCls = typeof col.cellClassName === 'function' ? col.cellClassName(row, idx) : (col.cellClassName || '');
                    const dynStyle = typeof col.cellStyle === 'function' ? col.cellStyle(row, idx) : col.cellStyle;
                    const tdTitle = typeof col.cellTitle === 'function' ? col.cellTitle(row, idx) : col.cellTitle;
                    const handleTdClick = typeof col.onCellClick === 'function' ? (e) => col.onCellClick(row, idx, e) : undefined;
                    const cls = [
                      mergeCls(baseTd, dynCls),
                      ALIGN_CLS[align] || '',
                      (col.mono || col.numeric) ? 'font-mono' : '',
                      (col.numeric || col.tabular) ? 'tabular-nums' : '',
                      col.nowrap ? 'whitespace-nowrap' : '',
                    ].filter(Boolean).join(' ');
                    const cellDir = col.dir !== undefined ? col.dir : (col.numeric ? 'ltr' : undefined);
                    const content = typeof col.render === 'function' ? col.render(row, idx) : row?.[col.key];
                    return (
                      <td key={col.key ?? ci} dir={cellDir} title={tdTitle} onClick={handleTdClick} className={cls} style={dynStyle}>
                        {content}
                      </td>
                    );
                  })}
                </tr>
                {expandedContent && (
                  <tr className={expandedRowClassName || 'bg-slate-50/70 dark:bg-slate-900/50'}>
                    <td colSpan={colSpan} className="p-3">{expandedContent}</td>
                  </tr>
                )}
              </React.Fragment>
            );
          })
        )}
      </tbody>
      {footer && <tfoot>{footer}</tfoot>}
    </table>
  );

  return wrap(tableNode);
}
