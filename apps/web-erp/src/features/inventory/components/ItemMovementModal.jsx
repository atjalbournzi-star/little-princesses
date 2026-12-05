import React from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import DataTable from '../../../components/ui/DataTable.jsx';
import { inventoryUtils } from '../utils/inventoryUtils.js';

// src/features/inventory/components/ItemMovementModal.jsx
// نافذة كارت الصنف وسجل الحركات التاريخية للوارد والمنصرف والمناقلات

export function ItemMovementModal({
  item,
  onClose,
  transactions = [],
  currencyDisplay = 'YER ﷼'
}) {
  if (!item) return null;

  const u = inventoryUtils || {};
  const getItemName = u.getItemName || (i => i?.item_name || i?.name || '');
  const getItemQty = u.getItemQty || (i => parseFloat(i?.qty || i?.quantity || 0) || 0);
  const getItemCost = u.getItemCost || (i => parseFloat(i?.unit_cost || i?.cost || 0) || 0);
  const getItemUnit = u.getItemUnit || (i => i?.unit || 'متر');

  const itemName = getItemName(item);
  const curQty = getItemQty(item);
  const curCost = getItemCost(item);
  const unit = getItemUnit(item);
  const itemId = String(item.id || '');
  const itemCode = String(item.item_code || item.code || '');

  // تصفية الحركات الخاصة بهذا الصنف
  const itemTxns = (transactions || []).filter(t => {
    const tInvId = String(t.inventory_id || '');
    const tRef = String(t.reference_id || '');
    const tNotes = String(t.notes || '');
    return tInvId === itemId || tRef.includes(itemCode) || tNotes.includes(itemName);
  });

  return (
    <AppModal isOpen onClose={onClose} variant="portal" size="3xl" hideHeader backdropClassName="bg-slate-950/70 backdrop-blur-md animate-fadeIn" panelClassName="relative dark:border-slate-700">
        
        {/* رأس النافذة */}
        <div className="lp-crm-portal-header px-5 py-3.5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <div className="lp-mini-medallion w-9 h-9 rounded-full flex items-center justify-center text-base font-bold">
              📋
            </div>
            <div>
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">كارت الصنف وسجل الحركات المخزنية (Item Ledger Card)</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">سجل تدقيق كامل للوارد، المنصرف، التسويات الجردية، والمناقلات</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs transition cursor-pointer"
          >
            ✕
          </button>
        </div>

        <div className="p-5 space-y-3.5">
          {/* بطاقة معلومات الصنف */}
          <div className="lp-crm-section-box grid grid-cols-2 sm:grid-cols-4 gap-3 p-3.5 bg-slate-50 dark:bg-[#0B132B]/70 border border-slate-200 dark:border-slate-800 rounded-2xl">
            <div>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">اسم الصنف:</span>
              <span className="font-bold text-xs text-slate-900 dark:text-white truncate block">{itemName}</span>
            </div>
            <div>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">الرصيد الفعلي الحالي:</span>
              <span className="font-mono font-bold text-xs text-teal-700 dark:text-teal-400">
                {curQty} {unit}
              </span>
            </div>
            <div>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">متوسط التكلفة:</span>
              <span className="font-mono font-bold text-xs text-slate-900 dark:text-white">
                {curCost.toLocaleString('en-US', { minimumFractionDigits: 2 })} {currencyDisplay}
              </span>
            </div>
            <div>
              <span className="text-[10.5px] text-slate-500 dark:text-slate-400 block">الموقع الحالي:</span>
              <span className="font-bold text-xs text-slate-500 dark:text-slate-400">{item.location || item.warehouse_name || '—'}</span>
            </div>
          </div>

          {/* جدول الحركات التاريخية */}
          <DataTable
            variant="financial"
            emptyMode="block"
            emptyMessage="لا توجد حركات سابقة مسجلة في كارت الصنف 📋"
            emptyClassName="text-center py-8 text-slate-500 dark:text-slate-400 text-xs"
            wrapperClassName="rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden max-h-72 overflow-y-auto"
            tableClassName="w-full text-xs"
            theadRowClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-bold border-b border-slate-200 dark:border-slate-800"
            thClassName="px-3 py-2.5 text-right"
            tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]"
            rowClassName="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40"
            tdClassName="px-3 py-2"
            rows={itemTxns}
            rowKey={(t, idx) => t.id || idx}
            columns={[
              { key: 'date', header: 'التاريخ', mono: true, cellClassName: 'text-slate-500 dark:text-slate-400 text-[11px]', render: (t) => (t.created_at ? t.created_at.split('T')[0] : '—') },
              { key: 'type', header: 'نوع الحركة', cellClassName: 'font-bold', render: (t) => <span className={`px-2 py-0.5 rounded text-[10px] ${t.transaction_type === 'WASTAGE' ? 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300' : (t.transaction_type === 'GAIN' ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300' : (t.transaction_type === 'TRANSFER' ? 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300' : 'bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400'))}`}>{t.transaction_type || 'حركة مخزنية'}</span> },
              { key: 'qty', header: 'الكمية', align: 'left', mono: true, cellClassName: (t) => `font-bold dir-ltr ${parseFloat(t.quantity || 0) > 0 ? 'text-emerald-600' : 'text-rose-600'}`, render: (t) => { const q = parseFloat(t.quantity || 0); return `${q > 0 ? `+${q}` : q} ${unit}`; } },
              { key: 'ref', header: 'رقم المرجع / السند', mono: true, cellClassName: 'text-[11px] text-slate-500 dark:text-slate-400', render: (t) => t.reference_id || t.id || '—' },
              { key: 'notes', header: 'البيان / الملاحظات', cellClassName: 'text-slate-500 dark:text-slate-400 text-[11px]', render: (t) => t.notes || '—' },
            ]}
          />

          <div className="flex justify-end pt-2 border-t border-slate-200 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="lp-crm-btn-secondary no-lift h-8 px-5 rounded-full border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs cursor-pointer"
            >
              إغلاق
            </button>
          </div>
        </div>
    </AppModal>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = ItemMovementModal;
}

export default ItemMovementModal;
