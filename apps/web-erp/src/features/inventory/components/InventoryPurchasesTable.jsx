import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import { UnitConversionService } from '../../../services/unitConversionService.js';

// src/features/inventory/components/InventoryPurchasesTable.jsx
// جدول استعراض فواتير التوريد والمشتريات المخزنية وتفاصيل الاستلام

export function InventoryPurchasesTable({ purchases = [], currencyDisplay = 'YER ﷼' }) {
  if (!purchases || purchases.length === 0) {
    return (
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-10 text-center text-slate-500 dark:text-slate-400 text-xs font-medium">
        لا توجد فواتير توريد مسجلة حالياً تطابق معايير البحث 🧾
      </div>
    );
  }

  const uom = UnitConversionService;

  const formatQtyAndUnit = (p) => {
    if (p.multi_unit_label) return p.multi_unit_label;
    if (p.items && p.items.length > 1) {
      const units = p.items.map(it => (uom ? uom.normalizeUnit(it.unit) : (it.unit || 'متر')));
      const uniqueUnits = Array.from(new Set(units));
      if (uniqueUnits.length === 1) {
        const sum = p.items.reduce((s, it) => s + (parseFloat(it.qty || it.quantity || 0)), 0);
        return `${sum.toLocaleString('en-US', { maximumFractionDigits: 2 })} ${uom ? uom.getUnitLabel(uniqueUnits[0]) : uniqueUnits[0]}`;
      }
      const lenUnits = ['متر', 'وار', 'سم', 'إنش', 'رول'];
      if (uniqueUnits.every(u => lenUnits.includes(u)) && uom) {
        const totalMeters = p.items.reduce((s, it) => s + uom.toMeters(parseFloat(it.qty || it.quantity || 0), it.unit), 0);
        return `${totalMeters.toFixed(1)} متر (موحد)`;
      }
      return `${p.items.length} أصناف (مشكل)`;
    }
    if (p.unit === 'مشكل') return 'أصناف متعددة (مشكل)';
    const qty = parseFloat(p.quantity || p.qty || 0);
    return `${qty.toLocaleString('en-US', { maximumFractionDigits: 2 })} ${p.unit || 'متر'}`;
  };

  const getNetInvoiceDisplay = (p) => {
    const curr = p.currency || (p.Original_Currency || currencyDisplay);
    const rate = parseFloat(p.exchange_rate || 1.0);
    const grandYer = parseFloat(p.grand_total_yer || p.total_amount_yer || 0);
    let netOrig = p.net_original_amount !== undefined ? parseFloat(p.net_original_amount) : 0;
    if (!netOrig || isNaN(netOrig)) {
      if (rate > 0 && grandYer > 0) netOrig = grandYer / rate;
      else netOrig = Math.max(0, (parseFloat(p.original_amount || p.total || 0) - (parseFloat(p.discount || 0))) + (parseFloat(p.shipping_cost || 0)) + (parseFloat(p.transfer_fee || 0)));
    }
    return { netOrig, curr, grandYer, isForeign: curr !== 'YER' && !String(curr).includes('YER') };
  };

  return (
    <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
      <DataTable
        variant="comfortable"
        wrapperClassName="overflow-x-auto"
        tableClassName="w-full text-xs"
        theadRowClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-semibold border-b border-slate-200 dark:border-slate-800"
        thClassName="px-4 py-3 text-right"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800 bg-white dark:bg-[#111C38]"
        rowClassName="hover:bg-fuchsia-50/40 dark:hover:bg-slate-800/40 transition-colors"
        tdClassName="px-4 py-3"
        rows={purchases}
        rowKey={(p, idx) => p.id || idx}
        columns={[
          { key: 'bill', header: 'رقم الفاتورة', mono: true, cellClassName: 'font-bold text-teal-700 dark:text-teal-400', render: (p, idx) => p.purchase_no || p.bill_no || `PUR-${idx + 1}` },
          { key: 'supplier', header: 'المورد', cellClassName: 'font-bold text-slate-900 dark:text-white', render: (p) => p.supplier_name || p.supplier || 'مورد عام' },
          { key: 'item', header: 'الصنف / الخامة الموردة', cellClassName: 'font-semibold text-slate-900 dark:text-white', cellTitle: (p) => (p.items && p.items.length > 0 ? p.items.map(it => it.item_name).join(' + ') : (p.fabric_name || p.item_name || p.item || 'صنف مشتريات')), render: (p) => (p.items && p.items.length > 0 ? p.items.map(it => it.item_name).join(' + ') : (p.fabric_name || p.item_name || p.item || 'صنف مشتريات')) },
          { key: 'qty', header: 'الكمية الموردة', mono: true, cellClassName: 'font-bold text-slate-900 dark:text-white', render: (p) => formatQtyAndUnit(p) },
          { key: 'unit_cost', header: 'سعر الوحدة', mono: true, cellClassName: 'text-slate-500 dark:text-slate-400', render: (p) => { const c = parseFloat(p.cost_per_unit || p.cost || p.price || 0); return (p.items && p.items.length > 1) ? 'متعدد' : (c > 0 ? c.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '—'); } },
          { key: 'net', header: 'صافي الفاتورة', mono: true, cellClassName: 'font-bold text-fuchsia-700 dark:text-pink-300', render: (p) => { const { netOrig, curr, grandYer, isForeign } = getNetInvoiceDisplay(p); return (<><div>{netOrig.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} <span className="text-[10px] font-normal font-sans">{curr}</span></div>{isForeign && grandYer > 0 && <div className="text-[9.5px] font-mono text-slate-500 dark:text-slate-400 font-normal">({grandYer.toLocaleString('en-US', { maximumFractionDigits: 0 })} YER)</div>}</>); } },
          { key: 'pay', header: 'طريقة الدفع', render: (p) => { const pPay = p.pay_type || p.payment_method || 'نقدي'; return <span className={`px-2.5 py-0.5 rounded-md text-[10.5px] font-semibold border ${pPay === 'آجل' ? 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800/60' : 'bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-300 border-sky-200 dark:border-sky-800/60'}`}>{pPay}</span>; } },
          { key: 'date', header: 'تاريخ التوريد', mono: true, cellClassName: 'text-slate-500 dark:text-slate-400 text-[11px]', render: (p) => String(p.date || p.created_at || '—').split('T')[0] },
          { key: 'status', header: 'الحالة', align: 'center', render: (p) => <span className="bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60 px-2 py-0.5 rounded-full text-[10.5px] font-bold">✅ {p.status || p.receipt_status || 'تم الاستلام'}</span> },
        ]}
      />
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = InventoryPurchasesTable;
}

export default InventoryPurchasesTable;
