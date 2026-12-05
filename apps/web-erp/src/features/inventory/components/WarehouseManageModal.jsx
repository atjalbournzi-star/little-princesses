import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect } from 'react';
import { inventoryUtils } from '../utils/inventoryUtils.js';

// src/features/inventory/components/WarehouseManageModal.jsx
// نافذة إدارة المستودعات (تعديل، تعطيل/تفعيل، حذف مشروط للمستودعات الخالية)
export function WarehouseManageModal({ isOpen, onClose, showToast, onWarehouseChanged, onOpenAddWarehouse, refreshKey = 0 }) {
  const [warehouses, setWarehouses] = useState([]);
  const [loading, setLoading] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState('');
  const [editLocation, setEditLocation] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const SYSTEM_CODES = ['WH-MAIN', 'WH-WORKSHOP', 'WH-SHOWROOM'];

  useEffect(() => {
    if (isOpen) fetchAllWarehouses();
  }, [isOpen, refreshKey]);

  const fetchAllWarehouses = async () => {
    setLoading(true);
    try {
      const res = await apiFetch('/api/warehouses?all=true').then(r => r.json());
      if (res?.success) setWarehouses(res.data || []);
    } catch {
      showToast?.('فشل تحميل بيانات المستودعات', 'error');
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  const startEdit = (wh) => { setEditingId(wh.id); setEditName(wh.name); setEditLocation(wh.location || ''); };
  const cancelEdit = () => { setEditingId(null); setEditName(''); setEditLocation(''); };

  const runWhAction = async (endpoint, body, fallbackMsg, onSuccess) => {
    setIsSubmitting(true);
    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json());
      if (res?.success) {
        showToast?.(res.message || fallbackMsg);
        onSuccess?.();
        await fetchAllWarehouses();
        await inventoryUtils?.refreshWarehouses?.();
        onWarehouseChanged?.();
      } else {
        showToast?.(res?.error || fallbackMsg, 'error');
      }
    } catch (err) {
      showToast?.(err.message || 'خطأ في الاتصال بالخادم', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSaveEdit = (wh) => {
    if (!editName.trim()) return showToast?.('اسم المستودع مطلوب ⚠️', 'error');
    runWhAction('/api/warehouses/update', { id: wh.id, name: editName.trim(), location: editLocation.trim() }, 'تم تحديث بيانات المستودع بنجاح ✅', cancelEdit);
  };

  const handleToggleStatus = (wh) => {
    if (SYSTEM_CODES.includes(wh.code || wh.id)) return showToast?.('لا يمكن تعطيل مستودعات النظام الأساسية 🔒', 'warning');
    const actionTxt = wh.is_active ? 'تعطيل' : 'تنشيط';
    if (!confirm(`هل أنت متأكد من ${actionTxt} المستودع [${wh.name}]؟`)) return;
    runWhAction('/api/warehouses/toggle-status', { id: wh.id }, `تم ${actionTxt} المستودع بنجاح`);
  };

  const handleDelete = (wh) => {
    if (SYSTEM_CODES.includes(wh.code || wh.id)) return showToast?.('محظور حوكمياً: لا يمكن حذف مستودعات النظام الأساسية 🔒', 'error');
    if ((wh.total_units || 0) > 0 || (wh.items_count || 0) > 0) return showToast?.(`لا يمكن حذف المستودع لوجود رصيد (${wh.total_units} وحدة) مسجل به ⚠️`, 'error');
    if (!confirm(`⚠️ تحذير حوكمي: هل تريد حذف المستودع الخالي [${wh.name}] وحسابه المرتبط نهائياً؟`)) return;
    runWhAction('/api/warehouses/delete', { id: wh.id }, 'تم حذف المستودع بنجاح 🗑️');
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 lp-ws-modal-backdrop backdrop-blur-sm" dir="rtl">
      <div className="absolute inset-0" onClick={onClose} />
      <div className="relative lp-ws-modal-card rounded-2xl w-full max-w-2xl max-h-[85vh] flex flex-col overflow-hidden">
        <div className="lp-ws-modal-header flex items-center justify-between gap-3 p-5">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-full lp-mini-medallion flex items-center justify-center shrink-0">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.9" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
              </svg>
            </div>
            <div className="min-w-0">
              <h2 className="font-bold text-sm md:text-base">إدارة المستودعات والفروع</h2>
              <p className="text-[11px] opacity-85 mt-0.5 truncate">تعديل المسميات، التحكم بالحالة، وإدارة الفروع المتوافقة مع الحوكمة المالية</p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {onOpenAddWarehouse && (
              <button
                type="button"
                onClick={onOpenAddWarehouse}
                className="lp-brand-cta h-8 px-3 rounded-xl text-xs font-extrabold flex items-center gap-1.5 cursor-pointer whitespace-nowrap"
              >
                <span>+ مستودع جديد</span>
              </button>
            )}
            <button onClick={onClose} className="no-lift w-8 h-8 rounded-full lp-radial-pill-btn flex items-center justify-center text-sm cursor-pointer leading-none">✕</button>
          </div>
        </div>

        <div className="p-5 overflow-y-auto space-y-3 flex-1">
          {loading ? (
            <div className="py-12 text-center text-sm animate-pulse" style={{ color: 'var(--lp-ws-text-muted)' }}>جاري تحميل قائمة المستودعات...</div>
          ) : warehouses.length === 0 ? (
            <div className="py-12 text-center text-sm" style={{ color: 'var(--lp-ws-text-muted)' }}>لا توجد مستودعات مسجلة حالياً</div>
          ) : (
            warehouses.map(wh => {
              const isSys = SYSTEM_CODES.includes(wh.code || wh.id);
              const isEditing = editingId === wh.id;
              const hasStock = (wh.total_units || 0) > 0 || (wh.items_count || 0) > 0;
              return (
                <div
                  key={wh.id}
                  className={`p-4 rounded-xl border transition ${wh.is_active ? 'shadow-xs' : 'border-dashed opacity-80'}`}
                  style={{
                    backgroundColor: wh.is_active ? 'var(--lp-ws-surface)' : 'var(--lp-ws-surface-muted)',
                    borderColor: 'var(--lp-ws-border)',
                  }}
                >
                  {isEditing ? (
                    <div className="space-y-3">
                      <div className="flex items-center justify-between border-b pb-2" style={{ borderColor: 'var(--lp-ws-border)' }}>
                        <span className="font-mono text-xs font-bold px-2 py-0.5 rounded-md" style={{ color: 'var(--lp-ws-medallion-fg)', backgroundColor: 'var(--lp-ws-medallion-bg)' }}>{wh.code}</span>
                        <span className="text-[11px]" style={{ color: 'var(--lp-ws-text-muted)' }}>تعديل بيانات المستودع</span>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div>
                          <label className="block text-[11px] font-semibold mb-1" style={{ color: 'var(--lp-ws-text-muted)' }}>اسم المستودع *</label>
                          <input className="w-full border rounded-lg px-2.5 py-1.5 text-xs" style={{ borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text)', backgroundColor: 'var(--lp-ws-surface)' }}
                            value={editName} onChange={e => setEditName(e.target.value)} disabled={isSubmitting} />
                        </div>
                        <div>
                          <label className="block text-[11px] font-semibold mb-1" style={{ color: 'var(--lp-ws-text-muted)' }}>الموقع / العنوان</label>
                          <input className="w-full border rounded-lg px-2.5 py-1.5 text-xs" style={{ borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text)', backgroundColor: 'var(--lp-ws-surface)' }}
                            value={editLocation} onChange={e => setEditLocation(e.target.value)} disabled={isSubmitting} />
                        </div>
                      </div>
                      <div className="flex justify-end gap-2 pt-1">
                        <button onClick={() => handleSaveEdit(wh)} disabled={isSubmitting} className="lp-brand-cta px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer">
                          {isSubmitting ? 'جاري الحفظ...' : 'حفظ التعديلات'}
                        </button>
                        <button onClick={cancelEdit} disabled={isSubmitting} className="px-3 py-1.5 rounded-lg border text-xs font-bold transition cursor-pointer" style={{ borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)', backgroundColor: 'var(--lp-ws-surface-muted)' }}>
                          إلغاء
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-mono text-xs font-bold px-2 py-0.5 rounded-md" style={{ color: 'var(--lp-ws-medallion-fg)', backgroundColor: 'var(--lp-ws-medallion-bg)' }}>{wh.code}</span>
                          <span className="font-bold text-sm" style={{ color: 'var(--lp-ws-text)' }}>{wh.name}</span>
                          {isSys && <span className="text-[10px] border px-2 py-0.5 rounded-full font-bold" style={{ backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' }}>نظام أساسي</span>}
                          <span className="text-[10px] px-2 py-0.5 rounded-full font-bold border" style={wh.is_active ? { backgroundColor: 'var(--lp-ws-success-bg)', color: 'var(--lp-ws-success)', borderColor: 'var(--lp-ws-success-border)' } : { backgroundColor: 'var(--lp-ws-surface-muted)', color: 'var(--lp-ws-text-muted)', borderColor: 'var(--lp-ws-border)' }}>
                            {wh.is_active ? 'نشط' : 'معطّل'}
                          </span>
                        </div>
                        <p className="text-xs flex items-center gap-1" style={{ color: 'var(--lp-ws-text-muted)' }}>{wh.location || 'لا يوجد عنوان محدد'}</p>
                        <p className="text-[11px]" style={{ color: 'var(--lp-ws-text-muted)' }}>
                          الأصناف: <strong className="font-mono tabular-nums" style={{ color: 'var(--lp-ws-text)' }}>{wh.items_count || 0}</strong> صنف |
                          إجمالي الوحدات: <strong className="font-mono tabular-nums" style={{ color: 'var(--lp-ws-text)' }}>{(wh.total_units || 0).toLocaleString()}</strong>
                        </p>
                      </div>
                      <div className="flex items-center gap-1.5 self-end sm:self-center">
                        <button onClick={() => startEdit(wh)} title="تعديل الاسم والموقع" className="px-2.5 py-1.5 text-xs rounded-lg border font-semibold transition cursor-pointer" style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text)' }}>
                          تعديل
                        </button>
                        {!isSys && (
                          <>
                            <button onClick={() => handleToggleStatus(wh)} title={wh.is_active ? 'تعطيل المستودع' : 'تنشيط المستودع'}
                              className="px-2.5 py-1.5 text-xs rounded-lg border font-semibold transition cursor-pointer"
                              style={wh.is_active ? { backgroundColor: 'var(--lp-ws-medallion-bg)', color: 'var(--lp-ws-medallion-fg)', borderColor: 'var(--lp-ws-medallion-border)' } : { backgroundColor: 'var(--lp-ws-success-bg)', color: 'var(--lp-ws-success)', borderColor: 'var(--lp-ws-success-border)' }}>
                              {wh.is_active ? 'تعطيل' : 'تنشيط'}
                            </button>
                            <button onClick={() => handleDelete(wh)} disabled={hasStock} title={hasStock ? 'لا يمكن الحذف لوجود رصيد أو أصناف' : 'حذف المستودع الخالي'}
                              className="px-2.5 py-1.5 text-xs disabled:opacity-40 border rounded-lg font-semibold transition cursor-pointer"
                              style={{ backgroundColor: 'var(--lp-ws-danger-bg)', color: 'var(--lp-ws-danger)', borderColor: 'var(--lp-ws-danger-border)' }}>
                              حذف
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        <div className="p-4 border-t flex justify-between items-center text-xs" style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)' }}>
          <span>المستودعات الأساسية السيادية محمية من التعطيل والحذف حفاظاً على استقرار العمليات.</span>
          <button onClick={onClose} className="px-4 py-2 border rounded-xl font-bold transition cursor-pointer" style={{ backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text)' }}>
            إغلاق
          </button>
        </div>
      </div>
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) module.exports = WarehouseManageModal;

export default WarehouseManageModal;
