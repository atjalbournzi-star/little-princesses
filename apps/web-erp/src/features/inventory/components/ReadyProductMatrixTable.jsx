import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/inventory/components/ReadyProductMatrixTable.jsx
// جدول مصفوفة الأعمار والألوان السريع لإدخال المقاسات والكميات والأسعار وتوليد الباركود

export const toNum = (v, dec) => String(v ?? '').replace(/[\u0660-\u0669]/g, d => String(d.charCodeAt(0) - 0x0660)).replace(dec ? /[^0-9.]/g : /[^0-9]/g, '');
export function ReadyProductMatrixTable({
  variants = [],
  onUpdateRow,
  onRemoveRow,
  styleCodePreview = 'LP-RD-NEW',
  currencyCode = 'YER'
}) {
  if (!variants || variants.length === 0) {
    return (
      <div className="p-4 rounded-xl border border-dashed border-slate-300 dark:border-slate-700 text-center text-xs text-slate-500 dark:text-slate-400">
        اختر عمراً أو أكثر من الشريط أعلاه لبناء مصفوفة المقاسات والباركود التلقائي
      </div>
    );
  }

  const cellInp = "w-full h-7 px-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] font-mono font-bold text-slate-900 dark:text-white outline-none focus:border-pink-500";

  return (
    <DataTable
      variant="compact"
      wrapperClassName="overflow-x-auto custom-scrollbar rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A]"
      tableClassName="w-full min-w-[680px] text-right border-collapse text-[11px]"
      theadClassName="bg-slate-50 dark:bg-slate-900/90 border-b border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200"
      theadRowClassName="h-7"
      thClassName="px-2 py-1"
      tbodyClassName="divide-y divide-slate-200 dark:divide-slate-800"
      rowClassName="hover:bg-slate-50/70 dark:hover:bg-slate-800/30"
      tdClassName="px-2 py-1.5"
      rows={variants}
      rowKey={(v, idx) => v._key || idx}
      columns={[
        { key: 'age_size', header: 'المقاس / العمر', nowrap: true, cellClassName: 'font-bold text-pink-700 dark:text-pink-300', render: (v, idx) => <input type="text" value={v.age_size} onChange={(e) => onUpdateRow(idx, 'age_size', e.target.value)} className="w-24 h-7 px-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] font-bold text-pink-700 dark:text-pink-300 outline-none focus:border-pink-500" /> },
        { key: 'color', header: 'اللون', render: (v, idx) => (<div className="flex items-center gap-1"><input type="color" value={v.color_hex || '#D00070'} onChange={(e) => onUpdateRow(idx, 'color_hex', e.target.value)} className="w-6 h-6 rounded border border-slate-300 dark:border-slate-700 cursor-pointer bg-transparent p-0 shrink-0" title="لون الفستان" /><input type="text" value={v.color_name || ''} onChange={(e) => onUpdateRow(idx, 'color_name', e.target.value)} className="w-20 h-7 px-1.5 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-[11px] text-slate-900 dark:text-white outline-none focus:border-pink-500" /></div>) },
        { key: 'stock_qty', header: 'الكمية', headerClassName: 'w-20', render: (v, idx) => <input type="text" inputMode="numeric" lang="en" dir="ltr" value={v.stock_qty ?? ''} onChange={(e) => onUpdateRow(idx, 'stock_qty', toNum(e.target.value, false))} className={cellInp + ' text-center tabular-nums'} /> },
        { key: 'cost_price', header: `التكلفة (${currencyCode})`, headerClassName: 'w-24', render: (v, idx) => <input type="text" inputMode="decimal" lang="en" dir="ltr" value={v.cost_price ?? ''} onChange={(e) => onUpdateRow(idx, 'cost_price', toNum(e.target.value, true))} className={cellInp + ' text-left tabular-nums'} /> },
        { key: 'selling_price', header: `سعر البيع (${currencyCode})`, headerClassName: 'w-24', render: (v, idx) => <input type="text" inputMode="decimal" lang="en" dir="ltr" value={v.selling_price ?? ''} onChange={(e) => onUpdateRow(idx, 'selling_price', toNum(e.target.value, true))} className={cellInp + ' text-left tabular-nums text-emerald-700 dark:text-emerald-400'} /> },
        { key: 'min_stock', header: 'حد التنبيه', headerClassName: 'w-20', render: (v, idx) => <input type="text" inputMode="numeric" lang="en" dir="ltr" value={v.min_stock ?? ''} onChange={(e) => onUpdateRow(idx, 'min_stock', toNum(e.target.value, false))} className={cellInp + ' text-center tabular-nums'} /> },
        { key: 'sku', header: 'SKU / باركود تلقائي', mono: true, nowrap: true, dir: 'ltr', cellClassName: 'text-[10px] text-slate-500 dark:text-slate-400', render: (v, idx) => `${v.sku || `${styleCodePreview}-${idx + 1}`} · ${v.barcode || 'تلقائي'}` },
        { key: 'remove', header: 'حذف', align: 'center', headerClassName: 'w-10', render: (_, idx) => <button type="button" onClick={() => onRemoveRow(idx)} className="w-6 h-6 rounded-md bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 text-xs font-bold cursor-pointer" title="إزالة السطر">✕</button> },
      ]}
    />
  );
}

export default ReadyProductMatrixTable;
