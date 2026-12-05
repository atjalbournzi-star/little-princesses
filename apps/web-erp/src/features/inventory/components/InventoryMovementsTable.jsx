import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/inventory/components/InventoryMovementsTable.jsx
// جدول استعراض سجل حركات وتدقيق المخزون والمناقلات العامة

export function InventoryMovementsTable({ transactions = [] }) {
  if (!transactions || transactions.length === 0) {
    return (
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-10 text-center text-slate-500 dark:text-slate-400 text-xs font-medium">
        لا توجد حركات مخزنية مسجلة في السجل العام 📊
      </div>
    );
  }

  const typeLabels = {
    PURCHASE_RECEIPT: 'توريد مشتريات 📥',
    PURCHASE_IN: 'توريد مشتريات 📥',
    PURCHASE_CANCEL: 'إلغاء توريد مشتريات ❌',
    PURCHASE_ADJUST: 'تعديل مشتريات ✏️',
    PRODUCTION_CONSUMPTION: 'صرف إنتاجي ✂️',
    SALE_OUT: 'صرف مبيعات 🛍️',
    TRANSFER: 'مناقلة مستودعية 🔄',
    TRANSFER_IN: 'وارد مناقلة 🔄',
    TRANSFER_OUT: 'صادر مناقلة 🔄',
    WASTAGE: 'تالف وهدر ⚠️',
    GAIN: 'فائض جردي ➕',
  };

  return (
    <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4">
      <div className="flex items-center gap-2 mb-4 pb-3 border-b border-slate-200 dark:border-slate-800">
        <span className="text-base font-bold text-slate-900 dark:text-white">سجل حركات وتدقيق المخزون والمناقلات 📊</span>
        <span className="text-xs bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400 px-2.5 py-0.5 rounded-full font-mono font-bold">
          {transactions.length} حركة
        </span>
      </div>
      <DataTable
        variant="financial"
        wrapperClassName="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800"
        tableClassName="w-full text-xs"
        theadRowClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-bold border-b border-slate-200 dark:border-slate-800"
        thClassName="px-3 py-2.5 text-right"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]"
        rowClassName="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40"
        tdClassName="px-3 py-2"
        rows={transactions}
        rowKey={(t, idx) => t.id || idx}
        columns={[
          { key: 'date', header: 'التاريخ', mono: true, cellClassName: 'text-slate-500 dark:text-slate-400 text-[11px]', render: (t) => (t.created_at ? t.created_at.split('T')[0] : '—') },
          { key: 'type', header: 'نوع الحركة', cellClassName: 'font-bold', render: (t) => { const isPos = parseFloat(t.quantity || 0) > 0; const cls = t.transaction_type === 'WASTAGE' ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' : (t.transaction_type === 'GAIN' || isPos ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300' : (t.transaction_type === 'TRANSFER' ? 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300' : 'bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400')); return <span className={`px-2 py-0.5 rounded text-[10px] ${cls}`}>{typeLabels[t.transaction_type] || t.transaction_type || 'حركة مخزنية'}</span>; } },
          { key: 'item', header: 'الصنف والمستودع', cellClassName: 'text-[11px] font-bold text-slate-900 dark:text-slate-100', render: (t) => (<><div>{t.item_name || t.fabric_id || t.inventory_id || '—'}</div><div className="text-[10px] text-slate-500 dark:text-slate-400 font-normal">{t.warehouse_name || 'المستودع الرئيسي'}</div></>) },
          { key: 'qty', header: 'الكمية', align: 'left', mono: true, cellClassName: (t) => `font-bold dir-ltr ${parseFloat(t.quantity || 0) > 0 ? 'text-emerald-600' : 'text-rose-600'}`, render: (t) => { const q = parseFloat(t.quantity || 0); return q > 0 ? `+${q}` : q; } },
          { key: 'cost', header: 'التكلفة (ر.ي)', align: 'left', mono: true, cellClassName: 'text-[11px] text-slate-500 dark:text-slate-400', render: (t) => { const u = parseFloat(t.unit_cost || 0); return u > 0 ? u.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 }) : '—'; } },
          { key: 'ref', header: 'المرجع', mono: true, cellClassName: 'text-[11px] text-slate-500 dark:text-slate-400', render: (t) => t.reference_id || t.id || '—' },
          { key: 'user', header: 'المستخدم', cellClassName: 'text-[11px] text-slate-500 dark:text-slate-400', render: (t) => t.user_name || t.created_by || 'النظام' },
          { key: 'notes', header: 'البيان', cellClassName: 'text-slate-500 dark:text-slate-400 text-[11px]', render: (t) => t.notes || '—' },
        ]}
      />
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = InventoryMovementsTable;
}

export default InventoryMovementsTable;
