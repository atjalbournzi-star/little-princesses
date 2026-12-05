import React from 'react';
import { CURRENCIES } from '../../../config/constants.js';
import { inventoryUtils } from '../utils/inventoryUtils.js';
import AppModal from '../../../components/ui/AppModal.jsx';

// src/features/inventory/components/InventoryAddItemModal.jsx
// نافذة منبثقة معيارية لإضافة صنف أو خامة جديدة للمخزون

export function InventoryAddItemModal({
  isOpen,
  onClose,
  formData,
  setFormData,
  handleQtyChange,
  handleCostChange,
  handleTotalChange,
  onSubmit,
  currency
}) {
  if (!isOpen) return null;

  const u = inventoryUtils || {};
  const categories = u.INVENTORY_CATEGORIES || ['أقمشة', 'بطانات', 'كلف وتطريز', 'إكسسوارات', 'فساتين جاهزة'];
  const warehouses = Array.isArray(u.WAREHOUSES) ? u.WAREHOUSES : [];

  const inputCls = "w-full h-9 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs font-medium placeholder:text-slate-400 focus:border-fuchsia-600 transition-all outline-none";
  const labelCls = "block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1";

  return (
    <AppModal
      isOpen={isOpen}
      onClose={onClose}
      variant="portal"
      size="2xl"
      closeOnBackdrop={false}
      backdropClassName="bg-slate-950/70 backdrop-blur-md animate-fadeIn"
      panelClassName="relative border-slate-200 dark:border-slate-700"
      title="إضافة صنف أو خامة جديدة للمخزون"
      subtitle="تسجيل مباشر في قواعد البيانات ومطابقة الأرصدة التلقائية"
      icon="📦"
      iconWrapClassName="lp-mini-medallion w-9 h-9 rounded-full flex items-center justify-center text-base font-bold shrink-0"
      closeIcon="✕"
    >
      <form onSubmit={onSubmit} className="p-5 space-y-3.5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className={labelCls}>اسم الصنف / القماش <span className="text-rose-600 dark:text-rose-400 font-bold">*</span></label>
            <input
              type="text"
              className={inputCls}
              value={formData.item_name}
              onChange={e => setFormData({ ...formData, item_name: e.target.value })}
              required
            />
          </div>

          <div>
            <label className={labelCls}>التصنيف</label>
            <select
              className={inputCls}
              value={formData.category}
              onChange={e => setFormData({ ...formData, category: e.target.value })}
            >
              {categories.map(c => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className={labelCls}>الكمية المتوفرة</label>
            <input
              type="number"
              step="0.1"
              className={inputCls + " font-mono font-bold"}
              value={formData.qty}
              onChange={handleQtyChange}
            />
          </div>

          <div>
            <label className={labelCls}>التكلفة الفردية</label>
            <input
              type="number"
              step="0.01"
              className={inputCls + " font-mono font-bold"}
              value={formData.cost}
              onChange={handleCostChange}
            />
          </div>

          <div>
            <label className={labelCls}>إجمالي القيمة</label>
            <input
              type="number"
              step="0.01"
              className={inputCls + " font-mono font-bold bg-slate-50 dark:bg-[#0F172A] text-teal-700 dark:text-teal-400"}
              value={formData.total_value}
              onChange={handleTotalChange}
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className={labelCls}>العملة</label>
            <select
              className={inputCls}
              value={formData.currency}
              onChange={e => setFormData({ ...formData, currency: e.target.value })}
            >
              {(typeof CURRENCIES !== 'undefined' ? CURRENCIES : ['YER ﷼', 'SAR ﷼', 'USD $']).map(c => (
                <option key={typeof c === 'object' ? c.value : c} value={typeof c === 'object' ? c.value : c}>
                  {typeof c === 'object' ? c.label : c}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className={labelCls}>موقع التخزين / المستودع</label>
            <select
              className={inputCls}
              value={formData.warehouse_id || formData.location}
              onChange={e => {
                const selWh = warehouses.find(w => w.id === e.target.value || w.code === e.target.value);
                setFormData({
                  ...formData,
                  warehouse_id: e.target.value,
                  location: selWh ? selWh.name : e.target.value
                });
              }}
            >
              <option value="">اختر المستودع...</option>
              {warehouses.map(w => (
                <option key={w.id || w.code} value={w.id || w.code}>
                  {w.name} ({w.code || w.id})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className={labelCls}>حد الأمان (نقطة إعادة الطلب)</label>
            <input
              type="number"
              step="1"
              className={inputCls + " font-mono font-bold"}
              value={formData.reorder_level || 5}
              onChange={e => setFormData({ ...formData, reorder_level: e.target.value })}
            />
          </div>
        </div>

        <div className="flex items-center justify-end gap-2.5 pt-4 border-t border-slate-200 dark:border-slate-800">
          <button
            type="button"
            onClick={onClose}
            className="lp-crm-btn-secondary no-lift h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-xs cursor-pointer"
          >
            إلغاء
          </button>

          <button
            type="submit"
            className="lp-brand-cta no-lift h-8 px-5 rounded-full font-extrabold text-xs shadow-xs transition flex items-center gap-1.5 cursor-pointer"
          >
            <span>💾</span>
            <span>حفظ الصنف في المخزون</span>
          </button>
        </div>
      </form>
    </AppModal>
  );
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = InventoryAddItemModal;
}

export default InventoryAddItemModal;
