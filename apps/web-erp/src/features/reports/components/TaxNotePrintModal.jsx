import React, { useRef } from 'react';
import AppModal from '../../../components/ui/AppModal.jsx';
import { OfflineQrCode } from '../../../components/print/OfflineQrCode.jsx';
import { BrandService } from '../../../services/brandService.js';
import { escapeHtml } from '../../../services/api/apiCore.js';
import { encodeZatcaTlv } from '../../../utils/zatcaTlv.js';

export function TaxNotePrintModal({ isOpen, onClose, note, company }) {
  const printRef = useRef(null);
  if (!isOpen || !note) return null;

  const brand = (typeof window !== 'undefined' && BrandService) ? BrandService.getProfile() : {};
  const compName = company?.company_name || brand.name || 'Little Princesses';
  const compVat = company?.tax_number || brand.taxNumber || '';
  const compCr = company?.commercial_register || brand.commercialRegister || '';
  const compPhone = company?.phone || brand.phone || '';
  const isCredit = note.note_type === 'CREDIT_NOTE';
  const titleAr = isCredit ? 'إشعار دائن ضريبي' : 'إشعار مدين ضريبي';
  const titleEn = isCredit ? 'Tax Credit Note' : 'Tax Debit Note';
  const cur = note.currency || 'YER';
  const fmt = (v) => Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const tlvPayload = note.tlv_qr_base64 || encodeZatcaTlv({
    sellerName: compName,
    vatNumber: compVat,
    timestampIso: note.issued_at_iso || `${note.note_date}T00:00:00Z`,
    totalWithVat: note.total_amount,
    vatAmount: note.tax_amount,
  });

  const onPrintTaxNote = () => {
    const content = printRef.current?.innerHTML || '';
    const win = window.open('', '_blank', 'width=820,height=920');
    if (!win) return;
    win.document.write(`<!DOCTYPE html><html dir="rtl" lang="ar-u-nu-latn"><head><meta charset="utf-8"><title>${escapeHtml(note.note_no)}</title><link rel="stylesheet" href="${window.location.origin}/static/vendor/fonts/fonts.css" /><script src="${window.location.origin}/static/vendor/tailwindcss.js"></script><style>body{font-family:'Inter','Cairo','Tajawal',sans-serif;direction:rtl;background:#fff;color:#111827;padding:18px}@media print{@page{size:A4 portrait;margin:10mm}}</style></head><body>${content}</body></html>`);
    win.document.close();
    win.focus();
    setTimeout(() => win.print(), 600);
  };

  return (
    <AppModal isOpen={isOpen} onClose={onClose} variant="portal" size="lg" hideHeader backdropClassName="p-3 sm:p-4 bg-black/70" panelClassName="dark:border-slate-700">
      <div className="lp-crm-portal-header px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">{titleAr}  {note.note_no}</h3>
          <p className="text-[11px] text-slate-500">مستند ضريبي مرحّل ومقفل (ZATCA Phase 1)</p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={onPrintTaxNote} className="lp-brand-cta h-8 px-4 rounded-full text-xs font-bold cursor-pointer"> طباعة الإشعار</button>
          <button type="button" onClick={onClose} className="lp-crm-btn-secondary w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 text-xs cursor-pointer"></button>
        </div>
      </div>

      <div className="p-5 overflow-y-auto max-h-[78vh] bg-slate-50 dark:bg-slate-950/60">
        <div ref={printRef} className="bg-white text-slate-900 rounded-2xl border border-slate-300 p-6 max-w-2xl mx-auto space-y-4">
          <div className="flex items-start justify-between border-b-2 border-slate-900 pb-3 gap-4">
            <div className="space-y-0.5 text-right">
              <h2 className="text-base font-black">{compName}</h2>
              {compVat && <p className="text-xs font-mono font-bold">الرقم الضريبي (VAT): {compVat}</p>}
              {compCr && <p className="text-xs font-mono text-slate-600">السجل التجاري (CR): {compCr}</p>}
              {compPhone && <p className="text-xs font-mono text-slate-600">هاتف: {compPhone}</p>}
            </div>
            <div className="text-left">
              <span className={`inline-block px-3 py-1 rounded-lg text-xs font-black border ${isCredit ? 'bg-rose-50 text-rose-800 border-rose-300' : 'bg-indigo-50 text-indigo-800 border-indigo-300'}`}>
                {titleAr}
              </span>
              <p className="text-[11px] font-bold text-slate-500 mt-1">{titleEn}</p>
              <p className="text-xs font-mono font-black mt-0.5">{note.note_no}</p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs bg-slate-50 p-3 rounded-xl border border-slate-200">
            <div><span className="text-slate-500">الفاتورة الأصلية: </span><strong className="font-mono">{note.original_order_no}</strong></div>
            <div><span className="text-slate-500">تاريخ ووقت الإصدار: </span><strong className="font-mono" dir="ltr">{(note.issued_at_iso || note.note_date || '').replace('T', ' ').replace('Z', '')}</strong></div>
            <div><span className="text-slate-500">العميل: </span><strong>{note.customer_name || note.customer_id}</strong></div>
            <div><span className="text-slate-500">رقم القيد اليومي: </span><strong className="font-mono">{note.journal_entry_no || note.journal_entry_id || ''}</strong></div>
          </div>

          <div className="p-3 rounded-xl bg-amber-50/70 border border-amber-200 text-xs">
            <span className="font-bold text-amber-900">سبب إصدار الإشعار: </span>
            <span className="text-slate-800">{note.reason}</span>
          </div>

          <div className="rounded-xl border border-slate-200 overflow-hidden text-xs">
            <div className="grid grid-cols-3 bg-slate-100 px-3 py-2 font-bold border-b border-slate-200">
              <span>البيان</span>
              <span className="text-center">الشريحة / النسبة</span>
              <span className="text-left">المبلغ ({cur})</span>
            </div>
            <div className="grid grid-cols-3 px-3 py-2 border-b border-slate-100">
              <span>المبلغ الصافي قبل الضريبة</span>
              <span className="text-center font-mono">{note.tax_category}</span>
              <span className="text-left font-mono font-bold">{fmt(note.subtotal)}</span>
            </div>
            <div className="grid grid-cols-3 px-3 py-2 border-b border-slate-200">
              <span>ضريبة القيمة المضافة (VAT)</span>
              <span className="text-center font-mono">{(Number(note.tax_rate || 0) * 100).toFixed(0)}%</span>
              <span className="text-left font-mono font-bold">{fmt(note.tax_amount)}</span>
            </div>
            <div className="grid grid-cols-3 px-3 py-2.5 bg-slate-50 font-black text-sm">
              <span className="col-span-2">الإجمالي شامل الضريبة</span>
              <span className="text-left font-mono">{fmt(note.total_amount)} {cur}</span>
            </div>
          </div>

          <div className="flex items-center justify-between pt-3 border-t border-dashed border-slate-300 gap-4">
            <div className="text-[11px] text-slate-600 space-y-1">
              <p className="font-bold text-slate-900">حالة المستند: مرحّل ومقفل نهائياً (Posted & Immutable)</p>
              <p>يمسح رمز QR بتطبيق هيئة الزكاة والضريبة والجمارك (ZATCA Phase 1 TLV).</p>
            </div>
            <div className="flex flex-col items-center shrink-0">
              <OfflineQrCode value={tlvPayload} size={115} alt="ZATCA TLV QR" className="w-24 h-24 border border-slate-900 p-1 rounded-md bg-white" />
              <span className="text-[9px] font-mono text-slate-500 mt-1">ZATCA TLV QR</span>
            </div>
          </div>
        </div>
      </div>
    </AppModal>
  );
}

export default TaxNotePrintModal;
