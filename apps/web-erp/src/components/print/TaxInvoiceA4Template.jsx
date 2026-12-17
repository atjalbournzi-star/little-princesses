// TaxInvoiceA4Template.jsx  Professional A4 B2B/B2C Tax Invoice (CSS Grid, Zero HTML table, Western 0-9)
import React from 'react';
import { OfflineQrCode } from './OfflineQrCode.jsx';

const formatA4Amount = (v) => Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function TaxInvoiceA4Template({
  brandProfile = {},
  orderNo = '',
  orderDate = '',
  custName = '',
  phone = '',
  order = {},
  prodName = '',
  qty = 1,
  total = 0,
  paid = 0,
  remaining = 0,
  cur = 'YER',
}) {
  const subtotal = Number(order?.subtotal ?? total ?? 0);
  const discount = Number(order?.discount ?? 0);
  const tax = Number(order?.tax ?? 0);
  const grandTotal = Number(order?.total_amount ?? total ?? 0);
  const items = Array.isArray(order?.items) && order.items.length > 0
    ? order.items
    : [{ product_name: prodName || 'فستان تفصيل فاخر', quantity: qty || 1, unit_price: subtotal / Math.max(1, qty || 1), tax_rate: tax > 0 ? 15 : 0, tax_amount: tax, total_price: grandTotal }];
  const qrValue = order?.zatca_qr_tlv || `${brandProfile.name || 'Little Princesses'}|${orderNo}|${orderDate}|${grandTotal.toFixed(2)}|${tax.toFixed(2)}`;

  return (
    <div dir="rtl" className="print-western-digits text-[#111827] text-xs space-y-4 p-2" data-testid="tax-invoice-a4-template">
      <div className="flex items-start justify-between gap-4 pb-3 border-b-2 border-[#701A75]">
        <div className="space-y-1">
          <h1 className="text-lg font-black text-[#701A75]">{brandProfile.name || 'الأميرات الصغيرات للأزياء'}</h1>
          <p className="text-[11px] text-slate-600">{brandProfile.address || 'صنعاء - اليمن'}</p>
          <div className="flex flex-wrap gap-3 text-[10.5px] font-mono text-slate-700">
            {brandProfile.commercialRegister && <span>السجل التجاري: {brandProfile.commercialRegister}</span>}
            {(brandProfile.vatNumber || brandProfile.vat_number) && <span>الرقم الضريبي: {brandProfile.vatNumber || brandProfile.vat_number}</span>}
            {brandProfile.phone && <span>هاتف: {brandProfile.phone}</span>}
          </div>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <div className="text-left font-mono space-y-0.5">
            <div className="text-sm font-black text-[#111827]">فاتورة ضريبية / Tax Invoice</div>
            <div className="text-[11px] font-bold text-[#701A75]">#{orderNo}</div>
            <div className="text-[10.5px] text-slate-600">{String(orderDate || '').slice(0, 10)}</div>
          </div>
          <OfflineQrCode value={qrValue} size={84} alt="ZATCA QR" className="w-20 h-20 border border-slate-200 rounded-lg p-1" />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 p-3 rounded-xl bg-slate-50 border border-slate-200 text-[11px]">
        <div className="space-y-0.5">
          <div className="font-extrabold text-slate-500">بيانات العميل / المشتري</div>
          <div className="font-bold text-slate-900">{custName || 'عميل نقدي'}</div>
          {phone && <div className="font-mono text-slate-700">{phone}</div>}
        </div>
        <div className="space-y-0.5">
          <div className="font-extrabold text-slate-500">معلومات الدفع والتحويل البنكي</div>
          <div>طريقة الدفع: <span className="font-bold">{order?.payment_method || 'نقد / تحويل'}</span></div>
          {(brandProfile.bankName || brandProfile.iban) && (
            <div className="font-mono text-[10.5px] text-slate-700">{brandProfile.bankName || ''} {brandProfile.iban || ''}</div>
          )}
        </div>
      </div>

      <div className="rounded-xl border border-slate-300 overflow-hidden">
        <div className="grid grid-cols-12 bg-slate-100 font-extrabold text-[11px] text-slate-800 border-b border-slate-300 px-3 py-2">
          <div className="col-span-5">الصنف / البيان</div>
          <div className="col-span-1 text-center">الكمية</div>
          <div className="col-span-2 text-left">سعر الوحدة</div>
          <div className="col-span-2 text-left">الضريبة</div>
          <div className="col-span-2 text-left">الإجمالي</div>
        </div>
        <div className="divide-y divide-slate-200">
          {items.map((it, idx) => (
            <div key={idx} className="grid grid-cols-12 px-3 py-2 text-[11px] items-center">
              <div className="col-span-5 font-bold text-slate-900">{it.product_name || prodName}</div>
              <div className="col-span-1 text-center font-mono">{Number(it.quantity || 1)}</div>
              <div className="col-span-2 text-left font-mono">{formatA4Amount(it.unit_price)}</div>
              <div className="col-span-2 text-left font-mono">{formatA4Amount(it.tax_amount)}</div>
              <div className="col-span-2 text-left font-mono font-bold">{formatA4Amount(it.total_price)}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="flex justify-end">
        <div className="w-full sm:w-72 rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1.5 text-[11px] font-mono">
          <div className="flex justify-between"><span>المجموع قبل الضريبة</span><span>{formatA4Amount(subtotal)} {cur}</span></div>
          {discount > 0 && <div className="flex justify-between text-rose-700"><span>الخصم</span><span>-{formatA4Amount(discount)} {cur}</span></div>}
          <div className="flex justify-between"><span>ضريبة القيمة المضافة</span><span>{formatA4Amount(tax)} {cur}</span></div>
          <div className="flex justify-between pt-1.5 border-t border-slate-300 text-xs font-black text-[#701A75]"><span>الإجمالي المستحق</span><span>{formatA4Amount(grandTotal)} {cur}</span></div>
          <div className="flex justify-between text-emerald-700"><span>المدفوع</span><span>{formatA4Amount(paid)} {cur}</span></div>
          <div className="flex justify-between text-amber-800 font-bold"><span>المتبقي</span><span>{formatA4Amount(remaining)} {cur}</span></div>
        </div>
      </div>
    </div>
  );
}

export default TaxInvoiceA4Template;
