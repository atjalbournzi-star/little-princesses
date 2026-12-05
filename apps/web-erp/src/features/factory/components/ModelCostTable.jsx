import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

/**
 * ModelCostTable - جدول التكلفة الفعلية وهوامش الربحية للموديلات
 * جزء من لوحة تحليلات ورشة الإنتاج (Factory Analytics)
 */
export function ModelCostTable({ modelsCosting = [], onRefresh }) {
  return (
    <div className="bg-white rounded-2xl border border-[#E8E5EA] shadow-[0_2px_12px_rgba(0,0,0,0.02)] overflow-hidden p-6 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#E8E5EA]">
        <div className="flex items-center gap-2.5">
          <span className="text-xl">📊</span>
          <div>
            <h3 className="font-bold text-sm text-[#25232A]">جدول التكلفة الفعلية وهوامش الربحية للموديلات (Cost & Margin Sheet)</h3>
            <p className="text-xs text-[#6F6B75] mt-0.5">احتساب تكلفة القماش + أجور الفنيين الأربعة ومقارنتها بسعر البيع ونسبة هامش الربح</p>
          </div>
        </div>
        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            className="h-8 px-3.5 rounded-full bg-[#FAFAFB] hover:bg-[#E8E5EA] text-[#25232A] font-bold text-xs border border-[#E8E5EA] transition flex items-center gap-1.5 cursor-pointer shadow-2xs self-start sm:self-auto"
          >
            <span>🔄</span>
            <span>تحديث البيانات</span>
          </button>
        )}
      </div>

      <DataTable
        variant="comfortable"
        wrapperClassName="overflow-x-auto rounded-xl border border-[#E8E5EA]"
        tableClassName="w-full text-xs"
        theadRowClassName="bg-[#FAFAFB] text-[#6F6B75] font-semibold border-b border-[#E8E5EA]"
        thClassName="px-4 py-3.5 whitespace-nowrap"
        tbodyClassName="divide-y divide-[#E8E5EA] bg-white"
        rowClassName="hover:bg-[#FAFAFB] transition-colors"
        tdClassName="px-4 py-3"
        emptyMessage="لا توجد بيانات تكاليف كافية حالياً، يتم الاحتساب تلقائياً مع تنفيذ أوامر التشغيل 🧵"
        emptyClassName="p-10 text-center text-[#6F6B75] font-medium"
        rows={modelsCosting}
        rowKey={(_, idx) => idx}
        columns={[
          { key: 'product', header: 'اسم الموديل والتصنيف', align: 'right', render: (m) => (<><div className="font-bold text-[#25232A] text-xs">{m.product_name}</div><div className="text-[10px] text-[#6F6B75] mt-0.5">{m.category || 'موديل تفصيل'}</div></>) },
          { key: 'pieces', header: 'القطع المنجزة', align: 'center', mono: true, cellClassName: 'font-bold text-[#8F2A87]', render: (m) => `${m.total_pieces_produced} قطعة` },
          { key: 'meters', header: 'متوسط القماش', align: 'center', mono: true, cellClassName: 'text-[#25232A]', render: (m) => `${m.avg_cut_meters} م` },
          { key: 'fabric_cost', header: 'تكلفة القماش', align: 'center', mono: true, cellClassName: 'text-[#6F6B75]', render: (m) => `${m.fabric_cost?.toLocaleString()} ر.ي` },
          { key: 'labor', header: 'أجور الفنيين (4 مراحل)', align: 'center', render: (m) => (<><div className="font-mono font-bold text-[#8F2A87]">{m.labor_cost?.toLocaleString()} ر.ي</div><div className="text-[9.5px] text-[#6F6B75]">قص {m.cutter_wage} • خياطة {m.tailor_wage}</div></>) },
          { key: 'unit_cost', header: 'إجمالي التكلفة الفعلية', align: 'center', mono: true, headerClassName: 'bg-purple-50/50', cellClassName: 'font-black text-purple-900 bg-purple-50/50', render: (m) => `${m.unit_cost?.toLocaleString()} ر.ي` },
          { key: 'selling_price', header: 'سعر البيع للجمهور', align: 'center', mono: true, cellClassName: 'font-bold text-[#007F8C]', render: (m) => `${m.selling_price?.toLocaleString()} ر.ي` },
          { key: 'unit_profit', header: 'صافي الربح / فستان', align: 'center', mono: true, headerClassName: 'bg-emerald-50/50', cellClassName: 'font-black text-emerald-800 bg-emerald-50/50', render: (m) => `+${m.unit_profit?.toLocaleString()} ر.ي` },
          { key: 'margin', header: 'نسبة الهامش %', align: 'center', render: (m) => <span className={`inline-block px-2.5 py-1 rounded-full text-xs font-black font-mono ${m.margin_pct >= 50 ? 'bg-emerald-100 text-emerald-800 border border-emerald-300' : (m.margin_pct >= 30 ? 'bg-blue-100 text-blue-800 border border-blue-300' : 'bg-amber-100 text-amber-800 border border-amber-300')}`}>{m.margin_pct}% {m.margin_rating}</span> },
        ]}
      />
    </div>
  );
}

export default ModelCostTable;
