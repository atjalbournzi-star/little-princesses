// PaginationBar.jsx  Shared Server-Side Pagination & Page-Size Control (<= 120 lines)
import React from 'react';

const PAGE_SIZES = [10, 25, 50, 100];

export function PaginationBar({
  page = 1,
  pageSize = 25,
  total = 0,
  totalPages = 1,
  loading = false,
  onPageChange,
  onPageSizeChange,
  searchValue,
  onSearchChange,
  searchPlaceholder = 'بحث سريع...',
  className = '',
}) {
  const safePage = Math.max(1, Number(page) || 1);
  const safeSize = Math.max(1, Number(pageSize) || 25);
  const safeTotal = Math.max(0, Number(total) || 0);
  const safePages = Math.max(1, Number(totalPages) || Math.ceil(safeTotal / safeSize) || 1);
  const startIdx = safeTotal === 0 ? 0 : (safePage - 1) * safeSize + 1;
  const endIdx = Math.min(safeTotal, safePage * safeSize);
  const btnCls = 'h-7 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 text-[11px] font-bold hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer transition';

  return (
    <div
      dir="rtl"
      data-testid="server-pagination-bar"
      className={`flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/60 text-[11px] ${className}`}
    >
      <div className="flex items-center gap-2 flex-wrap">
        <span className="font-bold text-slate-600 dark:text-slate-300 font-mono tabular-nums">
          عرض {startIdx.toLocaleString('en-US')}-{endIdx.toLocaleString('en-US')} من {safeTotal.toLocaleString('en-US')}
        </span>
        {typeof onSearchChange === 'function' && (
          <input
            type="search"
            value={searchValue ?? ''}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder={searchPlaceholder}
            className="h-7 w-44 sm:w-56 px-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 text-[11px] outline-none focus:border-fuchsia-600"
          />
        )}
      </div>

      <div className="flex items-center gap-1.5">
        {typeof onPageSizeChange === 'function' && (
          <select
            aria-label="عدد السجلات في الصفحة"
            value={safeSize}
            disabled={loading}
            onChange={(e) => onPageSizeChange(Number(e.target.value))}
            className="h-7 px-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 text-[11px] font-mono tabular-nums outline-none cursor-pointer"
          >
            {PAGE_SIZES.map((sz) => (
              <option key={sz} value={sz}>{sz} / صفحة</option>
            ))}
          </select>
        )}
        <button
          type="button"
          disabled={loading || safePage <= 1}
          onClick={() => onPageChange && onPageChange(safePage - 1)}
          className={btnCls}
        >
          السابق
        </button>
        <span className="px-2 font-bold text-slate-700 dark:text-slate-200 font-mono tabular-nums">
          {safePage.toLocaleString('en-US')} / {safePages.toLocaleString('en-US')}
        </span>
        <button
          type="button"
          disabled={loading || safePage >= safePages}
          onClick={() => onPageChange && onPageChange(safePage + 1)}
          className={btnCls}
        >
          التالي
        </button>
      </div>
    </div>
  );
}

export default PaginationBar;
