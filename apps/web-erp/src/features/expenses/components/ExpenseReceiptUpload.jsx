import React, { useRef, useState } from 'react';

export function ExpenseReceiptUpload({ attachmentUrl = '', attachmentName = '', onAttachmentChange, onClear }) {
  const fileInputRef = useRef(null);
  const [fileName, setFileName] = useState(attachmentName || '');
  const [isUploading, setIsUploading] = useState(false);

  const handleFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) { alert('حجم الملف كبير جداً (الحد الأقصى 10 ميجابايت)'); return; }
    setFileName(file.name);
    setIsUploading(true);
    try {
      const reader = new FileReader();
      reader.onload = (ev) => {
        const storagePath = `receipts_vault/rec_${Date.now()}_${file.name.replace(/[^a-zA-Z0-9._-]/g, '_')}`;
        onAttachmentChange && onAttachmentChange(ev.target.result, file.name, storagePath);
        setIsUploading(false);
      };
      reader.onerror = () => setIsUploading(false);
      reader.readAsDataURL(file);
    } catch { setIsUploading(false); }
  };

  const handleClear = (e) => {
    e.preventDefault(); e.stopPropagation(); setFileName('');
    if (fileInputRef.current) fileInputRef.current.value = '';
    onClear && onClear();
  };

  const hasAttachment = Boolean(attachmentUrl || fileName);
  return (
    <div className="relative inline-flex items-center shrink-0">
      <input ref={fileInputRef} type="file" accept="image/*,application/pdf" onChange={handleFileSelect} className="hidden" />
      {!hasAttachment ? (
        <button type="button" onClick={() => fileInputRef.current?.click()} disabled={isUploading} className="lp-crm-btn-secondary no-lift h-9 px-3 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-[11px] font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1.5 cursor-pointer transition select-none" title="إرفاق صورة فاتورة أو سند الصرف">
          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15.172 7l-6.586 6.586a2 2 0 102.828 2.828l6.414-6.586a4 4 0 00-5.656-5.656l-6.415 6.585a6 6 0 108.486 8.486L20.5 13" /></svg>
          <span>{isUploading ? 'جاري التحميل...' : 'إرفاق إيصال'}</span>
        </button>
      ) : (
        <div className="h-9 px-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl flex items-center gap-2 select-none">
          {attachmentUrl && !attachmentUrl.includes('application/pdf') ? (
            <img src={attachmentUrl} alt="Thumbnail" className="w-6 h-6 object-cover rounded shrink-0 border border-slate-200 dark:border-slate-700" />
          ) : (
            <span className="text-[10px] font-mono font-bold text-amber-600 dark:text-amber-400">PDF</span>
          )}
          <span className="text-[10.5px] text-slate-700 dark:text-slate-300 max-w-[110px] truncate font-mono" title={fileName || 'إيصال مرفق'}>{fileName || 'receipt'}</span>
          <button type="button" onClick={handleClear} className="text-rose-500 hover:text-rose-600 text-xs font-bold cursor-pointer" title="إزالة الإيصال">✕</button>
        </div>
      )}
    </div>
  );
}
export default ExpenseReceiptUpload;
