import React from 'react';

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

  return (
    <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4">
      <div className="flex items-center gap-2 mb-4 pb-3 border-b border-slate-200 dark:border-slate-800">
        <span className="text-base font-bold text-slate-900 dark:text-white">سجل حركات وتدقيق المخزون والمناقلات 📊</span>
        <span className="text-xs bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400 px-2.5 py-0.5 rounded-full font-mono font-bold">
          {transactions.length} حركة
        </span>
      </div>
      <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
        <table className="w-full text-xs">
          <thead>
            <tr className="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-bold border-b border-slate-200 dark:border-slate-800">
              <th className="px-3 py-2.5 text-right">التاريخ</th>
              <th className="px-3 py-2.5 text-right">نوع الحركة</th>
              <th className="px-3 py-2.5 text-right">الصنف والمستودع</th>
              <th className="px-3 py-2.5 text-left">الكمية</th>
              <th className="px-3 py-2.5 text-left">التكلفة (ر.ي)</th>
              <th className="px-3 py-2.5 text-right">المرجع</th>
              <th className="px-3 py-2.5 text-right">المستخدم</th>
              <th className="px-3 py-2.5 text-right">البيان</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]">
            {transactions.map((t, idx) => {
              const tQty = parseFloat(t.quantity || 0);
              const isPositive = tQty > 0;
              const dateStr = t.created_at ? t.created_at.split('T')[0] : '—';
              const uCost = parseFloat(t.unit_cost || 0);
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
                GAIN: 'فائض جردي ➕'
              };
              const typeLabel = typeLabels[t.transaction_type] || (t.transaction_type || 'حركة مخزنية');
              return (
                <tr key={t.id || idx} className="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40">
                  <td className="px-3 py-2 font-mono text-slate-500 dark:text-slate-400 text-[11px]">{dateStr}</td>
                  <td className="px-3 py-2 font-bold">
                    <span className={`px-2 py-0.5 rounded text-[10px] ${
                      t.transaction_type === 'WASTAGE' ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' :
                      t.transaction_type === 'GAIN' || isPositive ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300' :
                      t.transaction_type === 'TRANSFER' ? 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300' : 'bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400'
                    }`}>
                      {typeLabel}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-[11px] font-bold text-slate-900 dark:text-slate-100">
                    <div>{t.item_name || t.fabric_id || t.inventory_id || '—'}</div>
                    <div className="text-[10px] text-slate-500 dark:text-slate-400 font-normal">{t.warehouse_name || 'المستودع الرئيسي'}</div>
                  </td>
                  <td className={`px-3 py-2 font-mono font-bold text-left dir-ltr ${isPositive ? 'text-emerald-600' : 'text-rose-600'}`}>
                    {isPositive ? `+${tQty}` : tQty}
                  </td>
                  <td className="px-3 py-2 font-mono text-left text-[11px] text-slate-500 dark:text-slate-400">
                    {uCost > 0 ? uCost.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 }) : '—'}
                  </td>
                  <td className="px-3 py-2 font-mono text-[11px] text-slate-500 dark:text-slate-400">{t.reference_id || t.id || '—'}</td>
                  <td className="px-3 py-2 text-[11px] text-slate-500 dark:text-slate-400">{t.user_name || t.created_by || 'النظام'}</td>
                  <td className="px-3 py-2 text-slate-500 dark:text-slate-400 text-[11px]">{t.notes || '—'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = InventoryMovementsTable;
}

export default InventoryMovementsTable;
