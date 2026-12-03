import React, { useState } from 'react';

export function StudioModals({
  customModalOpen, onCloseCustomModal, onConfirmAddCustom,
  jsonModalOpen, onCloseJsonModal, jsonPayload, whatsappText, onCopyText,
  onApprove, syncStatus
}) {
  const [name, setName] = useState('');
  const [mult, setMult] = useState(1);
  const [color, setColor] = useState('#d00070');

  const handleAddCustom = (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    onConfirmAddCustom(name.trim(), mult, color);
    setName('');
    onCloseCustomModal();
  };

  const backdrop = "fixed inset-0 bg-slate-900/50 dark:bg-slate-950/80 backdrop-blur-xs flex items-center justify-center z-50 p-4 select-none";
  const closeBtn = "w-7 h-7 rounded-full bg-slate-100 hover:bg-rose-50 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-500 hover:text-rose-700 dark:text-slate-300 dark:hover:text-white flex items-center justify-center text-xs font-bold cursor-pointer transition";
  const radioCls = (on) => `flex items-center gap-2 p-2.5 rounded-xl border cursor-pointer transition font-semibold ${on ? 'border-rose-300 bg-rose-50/70 text-rose-800 dark:border-pink-700 dark:bg-pink-950/40 dark:text-pink-200' : 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-slate-700 dark:text-slate-300'}`;

  return (
    <>
      {customModalOpen && (
        <div className={backdrop} dir="rtl">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] max-w-md w-full p-5 shadow-2xl text-right space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold">+</span>
                <h3 className="text-[13px] font-extrabold text-slate-900 dark:text-white">إضافة خط قياس مخصص للموديل</h3>
              </div>
              <button type="button" onClick={onCloseCustomModal} className={closeBtn}>✕</button>
            </div>

            <form onSubmit={handleAddCustom} className="space-y-3.5">
              <div>
                <label className="text-[11px] font-bold text-slate-700 dark:text-slate-300 block mb-1">اسم القياس (بالعربية):</label>
                <input type="text" required placeholder="مثال: وسع الرقبة، عرض الذيل..." value={name} onChange={(e) => setName(e.target.value)} className="w-full h-9 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 focus:border-rose-400 rounded-xl px-3 text-xs text-slate-900 dark:text-white outline-none transition" />
              </div>
              <div>
                <label className="text-[11px] font-bold text-slate-700 dark:text-slate-300 block mb-1">طريقة حساب المقاس:</label>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <label className={radioCls(mult === 1)}><input type="radio" name="customMult" value="1" checked={mult === 1} onChange={() => setMult(1)} className="accent-rose-600" /><span>مباشر (1:1) للأطوال</span></label>
                  <label className={radioCls(mult === 2)}><input type="radio" name="customMult" value="2" checked={mult === 2} onChange={() => setMult(2)} className="accent-rose-600" /><span>محيط (×2) للدوران</span></label>
                </div>
              </div>
              <div>
                <label className="text-[11px] font-bold text-slate-700 dark:text-slate-300 block mb-1">لون خط القياس:</label>
                <div className="flex items-center gap-2.5">
                  <input type="color" value={color} onChange={(e) => setColor(e.target.value)} className="w-9 h-8 rounded-lg bg-transparent border border-slate-200 dark:border-slate-700 cursor-pointer" />
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">اختر لوناً مميزاً على القماش</span>
                </div>
              </div>
              <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
                <button type="button" onClick={onCloseCustomModal} className="h-8 px-4 rounded-full bg-white hover:bg-slate-100 dark:bg-slate-800 dark:hover:bg-slate-700 text-[11px] font-bold text-slate-700 dark:text-slate-200 border border-slate-300 dark:border-slate-700 cursor-pointer transition">إلغاء</button>
                <button type="submit" className="lp-brand-cta h-8 px-5 rounded-full text-[11px] font-bold cursor-pointer shadow-xs transition">إضافة للوحة</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {jsonModalOpen && (
        <div className={backdrop} dir="rtl">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-[20px] max-w-2xl w-full p-5 shadow-2xl flex flex-col max-h-[85vh] text-right">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <span className="lp-mini-medallion w-8 h-8 rounded-full flex items-center justify-center text-xs">⚡</span>
                <h3 className="text-[13px] font-extrabold text-slate-900 dark:text-white">اعتماد وإرسال المقاسات للنظام</h3>
              </div>
              <button type="button" onClick={onCloseJsonModal} className={closeBtn}>✕</button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 my-3.5 overflow-y-auto flex-1">
              <div className="flex flex-col">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[11px] font-bold text-emerald-700 dark:text-emerald-400">كائن JSON المعتمد:</span>
                  <button type="button" onClick={() => onCopyText(JSON.stringify(jsonPayload, null, 2), 'تم نسخ الـ JSON!')} className="h-6 px-2.5 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-[10.5px] font-bold text-slate-700 dark:text-slate-200 cursor-pointer">نسخ</button>
                </div>
                <pre className="flex-1 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-3 text-[10.5px] font-mono text-emerald-700 dark:text-emerald-300 overflow-auto dir-ltr text-left max-h-64">{JSON.stringify(jsonPayload, null, 2)}</pre>
              </div>
              <div className="flex flex-col">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[11px] font-bold text-rose-700 dark:text-pink-300">نص الواتساب المنسق:</span>
                  <button type="button" onClick={() => onCopyText(whatsappText, 'تم نسخ نص الواتساب!')} className="h-6 px-2.5 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-[10.5px] font-bold text-slate-700 dark:text-slate-200 cursor-pointer">نسخ</button>
                </div>
                <textarea readOnly value={whatsappText} className="flex-1 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-3 text-xs text-slate-800 dark:text-slate-200 leading-relaxed outline-none resize-none max-h-64" />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
              <button type="button" onClick={onCloseJsonModal} className="h-8 px-4 rounded-full bg-white hover:bg-slate-100 dark:bg-slate-800 dark:hover:bg-slate-700 text-[11px] font-bold text-slate-700 dark:text-slate-200 border border-slate-300 dark:border-slate-700 cursor-pointer">إغلاق</button>
              {onApprove && (
                <button type="button" onClick={() => { onApprove(); onCloseJsonModal(); }} disabled={syncStatus === 'saving'} className="lp-brand-cta h-8 px-5 rounded-full text-[11px] font-bold shadow-xs cursor-pointer disabled:opacity-50">
                  {syncStatus === 'saving' ? 'جارٍ الاعتماد...' : 'اعتماد وحفظ للمعمل'}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
export default StudioModals;
