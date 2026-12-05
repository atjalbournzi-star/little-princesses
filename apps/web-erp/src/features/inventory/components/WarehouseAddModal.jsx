import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState } from 'react';
import { inventoryUtils } from '../utils/inventoryUtils.js';

// src/features/inventory/components/WarehouseAddModal.jsx
// نافذة إضافة مستودع جديد وربطه بشجرة الحسابات والوحدات المختلفة
export function WarehouseAddModal({ isOpen, onClose, onWarehouseAdded, showToast }) {
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [location, setLocation] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [codeError, setCodeError] = useState('');

  if (!isOpen) return null;

  const handleCodeChange = (val) => {
    const clean = val.toUpperCase().replace(/[^A-Z0-9\-]/g, '');
    setCode(clean);
    setCodeError('');
  };

  const buildCode = () => {
    const c = code.trim();
    return c.startsWith('WH-') ? c : (c ? `WH-${c}` : '');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const finalCode = buildCode();
    if (!name.trim()) return showToast?.('اسم المستودع مطلوب ⚠️', 'error');
    if (!finalCode) return showToast?.('رمز المستودع مطلوب ⚠️', 'error');
    if (finalCode === 'WH-') return showToast?.('أدخل رمزاً صالحاً للمستودع ⚠️', 'error');

    setIsSubmitting(true);
    try {
      const res = await apiFetch('/api/warehouses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name.trim(), code: finalCode, location: location.trim() })
      }).then(r => r.json());

      if (res?.success) {
        // تحديث قائمة المستودعات الحية في الذاكرة
        await inventoryUtils?.refreshWarehouses?.();
        showToast?.(res.message || `تم إنشاء المستودع ${finalCode} بنجاح 🏢✅`);
        onWarehouseAdded?.(res.data);
        handleClose();
      } else {
        const errMsg = res?.error || res?.message || 'فشل إنشاء المستودع';
        if (errMsg.includes('مستخدم مسبقاً')) setCodeError(errMsg);
        showToast?.(errMsg, 'error');
      }
    } catch (err) {
      showToast?.(err.message || 'خطأ في الاتصال بالخادم', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleClose = () => {
    setName(''); setCode(''); setLocation(''); setCodeError('');
    onClose?.();
  };

  const inputCls = 'w-full h-9 border border-slate-200 dark:border-slate-700 rounded-xl px-3 text-xs text-slate-900 dark:text-white focus:outline-none focus:border-fuchsia-600 bg-white dark:bg-[#0F172A]';
  const labelCls = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center" dir="rtl">
      <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={handleClose} />
      <div className="lp-crm-portal-card relative bg-white dark:bg-[#111C38] rounded-[24px] shadow-2xl border border-slate-200 dark:border-slate-700 w-full max-w-md mx-4 overflow-hidden">
        <div className="lp-crm-portal-header flex items-center justify-between px-5 py-3.5 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <span className="text-2xl">🏢</span>
            <div>
              <h2 className="font-bold text-slate-900 dark:text-white text-sm">إضافة مستودع جديد</h2>
              <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5">يُنشئ حساب جرد مرتبط في شجرة الحسابات تلقائياً</p>
            </div>
          </div>
          <button onClick={handleClose} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 flex items-center justify-center text-xs cursor-pointer leading-none">✕</button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div>
            <label className={labelCls}>اسم المستودع <span className="text-rose-600 dark:text-rose-400">*</span></label>
            <input className={inputCls} value={name}
              onChange={e => setName(e.target.value)} disabled={isSubmitting} autoFocus />
          </div>

          <div>
            <label className={labelCls}>رمز المستودع (كود) <span className="text-rose-600 dark:text-rose-400">*</span></label>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-teal-700 dark:text-teal-400 bg-sky-50 dark:bg-sky-950/50 border border-sky-200 dark:border-sky-800/60 rounded-lg px-2 py-2.5 whitespace-nowrap">WH-</span>
              <input className={inputCls + (codeError ? ' border-rose-500' : '')} value={code}
                onChange={e => handleCodeChange(e.target.value)} disabled={isSubmitting} />
            </div>
            {codeError && <p className="text-[10px] text-rose-600 dark:text-rose-400 mt-1">{codeError}</p>}
            {code && <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1">الكود النهائي: <span className="font-mono font-bold text-teal-700 dark:text-teal-400">{buildCode()}</span></p>}
          </div>

          <div>
            <label className={labelCls}>الموقع / العنوان (اختياري)</label>
            <input className={inputCls} value={location}
              onChange={e => setLocation(e.target.value)} disabled={isSubmitting} />
          </div>

          <div className="lp-crm-section-box bg-slate-50 dark:bg-[#0B132B]/70 rounded-2xl p-3 border border-slate-200 dark:border-slate-800">
            <p className="text-[10.5px] text-slate-500 dark:text-slate-400">
              📊 سيُنشئ النظام تلقائياً حساب جرد في شجرة الحسابات
            </p>
          </div>

          <div className="flex gap-3 pt-1">
            <button type="submit" disabled={isSubmitting}
              className="lp-brand-cta no-lift flex-1 h-9 font-bold rounded-full text-xs shadow-xs transition disabled:opacity-50 cursor-pointer">
              {isSubmitting ? '⏳ جاري الإنشاء...' : '🏢 إنشاء المستودع'}
            </button>
            <button type="button" onClick={handleClose}
              className="lp-crm-btn-secondary no-lift px-5 h-9 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold rounded-full text-xs transition cursor-pointer">
              إلغاء
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) module.exports = WarehouseAddModal;

export default WarehouseAddModal;
