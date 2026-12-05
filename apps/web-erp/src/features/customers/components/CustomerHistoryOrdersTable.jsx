import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/customers/components/CustomerHistoryOrdersTable.jsx
export function CustomerHistoryOrdersTable({ customerOrders = [], voucherCurr = '' }) {
  return (
    <div className="space-y-1.5" data-testid="customer-history-orders-section">
      <h4 className="text-xs font-bold text-slate-800 dark:text-white flex items-center gap-1.5">
        <span>🛍️ سجل الطلبات السابقة ({customerOrders.length})</span>
      </h4>
      <DataTable
        variant="compact"
        emptyMode="block"
        emptyMessage="لا توجد طلبات سابقة مسجلة لهذا العميل حتى الآن"
        emptyClassName="text-center py-4 text-xs text-slate-500 dark:text-slate-400 font-medium bg-slate-50/70 dark:bg-transparent"
        wrapperClassName="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/75 dark:bg-[#0F172A]/40"
        tableClassName="w-full text-right border-collapse"
        theadRowClassName="h-6 bg-slate-100 dark:bg-[#0F172A] text-slate-600 dark:text-slate-400 font-bold text-[10px] uppercase border-b border-slate-200 dark:border-slate-800"
        thClassName="px-2 py-0.5"
        tbodyClassName="divide-y divide-slate-200 dark:divide-slate-800/60 bg-white dark:bg-transparent"
        rowClassName="h-6 max-h-6 hover:bg-slate-50 dark:hover:bg-slate-800/40 text-[10px] text-slate-800 dark:text-white"
        tdClassName="px-2 py-0.5"
        rows={customerOrders}
        rowKey={(o) => o.id || o.order_no}
        columns={[
          { key: 'order_no', header: 'رقم الطلب', mono: true, cellClassName: 'font-bold text-pink-600 dark:text-pink-400', render: (o) => o.order_no || ('ORD-' + o.id) },
          { key: 'date', header: 'التاريخ', mono: true, cellClassName: 'text-slate-500 dark:text-slate-400 text-[9.5px]', render: (o) => o.order_date || o.created_at || '—' },
          { key: 'product', header: 'الموديل / الفستان', cellClassName: 'font-semibold text-slate-900 dark:text-white', render: (o) => o.product_name || o.product || '—' },
          { key: 'child', header: 'الاسم', cellClassName: 'text-slate-600 dark:text-slate-300', render: (o) => o.child_name || '—' },
          { key: 'total', header: 'الإجمالي', align: 'center', mono: true, cellClassName: 'font-bold text-slate-900 dark:text-white', render: (o) => `${parseFloat(o.total || o.total_amount || 0).toLocaleString('en-US')} ${o.currency || voucherCurr || ''}`.trim() },
          { key: 'paid', header: 'المدفوع', align: 'center', mono: true, cellClassName: 'text-emerald-600 dark:text-emerald-400 font-bold', render: (o) => `${parseFloat(o.paid || o.paid_amount || 0).toLocaleString('en-US')} ${o.currency || voucherCurr || ''}`.trim() },
          { key: 'status', header: 'الحالة', align: 'center', render: (o) => <span className="text-[9px] font-bold px-1.5 py-0.2 rounded-full bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800/40">{o.status || '—'}</span> },
        ]}
      />
    </div>
  );
}

export default CustomerHistoryOrdersTable;
