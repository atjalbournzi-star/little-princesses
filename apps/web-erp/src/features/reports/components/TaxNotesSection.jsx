import React, { useState, useEffect, useCallback } from 'react';
import { taxNotesAPI } from '../../../services/api/accountingApi.js';
import { salesAPI } from '../../../services/api/ordersApi.js';
import AppModal from '../../../components/ui/AppModal.jsx';
import DataTable from '../../../components/ui/DataTable';
import { getLocalTodayIso } from '../../../config/constants.js';
import { VAT_OPTIONS, VAT_REPORT_ORDER, vatRateFor } from '../../../utils/vatHelper.js';
import { TaxNotePrintModal } from './TaxNotePrintModal.jsx';

const DEFAULT_VAT_CAT = VAT_REPORT_ORDER[0];
const EMPTY_FORM = () => ({
  original_order_id: '', note_type: 'CREDIT_NOTE', net_amount: '',
  tax_category: DEFAULT_VAT_CAT, tax_rate: String(vatRateFor(DEFAULT_VAT_CAT)), note_date: getLocalTodayIso(), reason: '',
});

export function TaxNotesSection({ dateRange = {}, fmtMoney, onNoteCreated }) {
  const [notes, setNotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [orders, setOrders] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [errMsg, setErrMsg] = useState('');
  const [printCtx, setPrintCtx] = useState(null);

  const loadNotes = useCallback(async () => {
    setLoading(true);
    const params = {};
    if (dateRange?.start) params.start_date = dateRange.start;
    if (dateRange?.end) params.end_date = dateRange.end;
    const rows = await taxNotesAPI.list(params);
    setNotes(rows);
    setLoading(false);
  }, [dateRange?.start, dateRange?.end]);

  useEffect(() => { loadNotes(); }, [loadNotes]);

  const openCreateModal = async () => {
    setForm(EMPTY_FORM());
    setErrMsg('');
    setShowCreate(true);
    if (orders.length === 0) {
      const res = await salesAPI.getOrders();
      const valid = (res?.data || []).filter((o) => !['cancelled', 'canceled', 'draft', 'ملغي', 'ملغى'].includes(String(o.status || '').toLowerCase()));
      setOrders(valid);
    }
  };

  const handleOpenPrint = async (row) => {
    try {
      const detail = await taxNotesAPI.getDetail(row.id);
      setPrintCtx(detail);
    } catch (e) {
      setPrintCtx({ note: row, company: null });
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrMsg('');
    setSubmitting(true);
    try {
      const rate = vatRateFor(form.tax_category) > 0 ? form.tax_rate : '0';
      const created = await taxNotesAPI.create({ ...form, tax_rate: rate });
      setShowCreate(false);
      await loadNotes();
      onNoteCreated && onNoteCreated();
      if (created?.note) setPrintCtx(created);
    } catch (err) {
      setErrMsg(err?.message || 'تعذر إصدار الإشعار الضريبي');
    } finally {
      setSubmitting(false);
    }
  };

  const netVal = Math.max(0, parseFloat(form.net_amount || 0) || 0);
  const baseRate = vatRateFor(form.tax_category);
  const rateVal = baseRate > 0 ? (parseFloat(form.tax_rate || baseRate) || 0) : 0;
  const taxPreview = netVal * rateVal;
  const totalPreview = netVal + taxPreview;
  const inputCls = 'w-full h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs text-slate-900 dark:text-white outline-none focus:border-pink-400';

  return (
    <div className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] overflow-hidden">
      <div className="px-4 py-2.5 bg-slate-50/80 dark:bg-[#0F172A] border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-extrabold text-xs text-slate-900 dark:text-white">3. إشعارات الدائن والمدين الضريبية (ZATCA Credit / Debit Notes)</h3>
          <p className="text-[10.5px] text-slate-500">مرتبطة بالفاتورة الأصلية وحساب ضريبة المخرجات (204) مع رمز TLV QR ومقفلة ضد الحذف</p>
        </div>
        <button type="button" onClick={openCreateModal} className="lp-brand-cta h-8 px-3.5 rounded-full text-[11px] font-bold cursor-pointer">
          + إصدار إشعار ضريبي
        </button>
      </div>

      <DataTable
        rows={notes}
        rowKey={(r) => r.id}
        emptyMessage={loading ? 'جاري تحميل الإشعارات الضريبية...' : 'لا توجد إشعارات دائن أو مدين ضريبية في هذه الفترة.'}
        theadRowClassName="h-8 bg-slate-50/50 dark:bg-slate-900/50 text-slate-600 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800"
        tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800/80"
        rowClassName="h-9 hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40"
        columns={[
          { key: 'no', header: 'رقم الإشعار', cellClassName: 'font-mono font-bold text-slate-900 dark:text-white', render: (r) => r.note_no },
          {
            key: 'type', header: 'النوع', render: (r) => (
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${r.note_type === 'CREDIT_NOTE' ? 'bg-rose-50 text-rose-700 border-rose-200' : 'bg-indigo-50 text-indigo-700 border-indigo-200'}`}>
                {r.note_type === 'CREDIT_NOTE' ? 'إشعار دائن (CN)' : 'إشعار مدين (TDN)'}
              </span>
            ),
          },
          { key: 'ord', header: 'الفاتورة الأصلية', cellClassName: 'font-mono text-xs', render: (r) => r.original_order_no },
          { key: 'cust', header: 'العميل', render: (r) => r.customer_name || r.customer_id },
          { key: 'date', header: 'التاريخ', cellClassName: 'font-mono text-xs', render: (r) => r.note_date },
          { key: 'vat', header: 'الضريبة', numeric: true, cellClassName: 'font-mono text-pink-600 font-bold', render: (r) => `${fmtMoney(r.tax_amount)} ${r.currency}` },
          { key: 'tot', header: 'الإجمالي', numeric: true, cellClassName: 'font-mono font-extrabold', render: (r) => `${fmtMoney(r.total_amount)} ${r.currency}` },
          {
            key: 'act', header: 'طباعة / QR', render: (r) => (
              <button type="button" onClick={() => handleOpenPrint(r)} className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-[10.5px] font-bold cursor-pointer">
                 عرض وQR
              </button>
            ),
          },
        ]}
      />

      <AppModal isOpen={showCreate} onClose={() => setShowCreate(false)} variant="portal" size="md" hideHeader backdropClassName="p-3 bg-black/70" panelClassName="dark:border-slate-700">
        <div className="lp-crm-portal-header px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">إصدار إشعار دائن / مدين ضريبي</h3>
          <button type="button" onClick={() => setShowCreate(false)} className="lp-crm-btn-secondary w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 text-xs cursor-pointer"></button>
        </div>
        <form onSubmit={handleSubmit} className="p-4 space-y-3 text-right" dir="rtl">
          {errMsg && <div className="p-2.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-bold">{errMsg}</div>}
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block text-[11px] font-bold mb-1">نوع الإشعار *</label>
              <select className={inputCls} value={form.note_type} onChange={(e) => setForm({ ...form, note_type: e.target.value })}>
                <option value="CREDIT_NOTE">إشعار دائن (تخفيض فاتورة  CN)</option>
                <option value="DEBIT_NOTE">إشعار مدين (رسوم إضافية  TDN)</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-bold mb-1">تاريخ الإشعار *</label>
              <input type="date" required dir="ltr" className={`${inputCls} font-mono`} value={form.note_date} onChange={(e) => setForm({ ...form, note_date: e.target.value })} />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-bold mb-1">الفاتورة / الطلب الأصلي *</label>
            {orders.length > 0 ? (
              <select required className={inputCls} value={form.original_order_id} onChange={(e) => setForm({ ...form, original_order_id: e.target.value })}>
                <option value="">-- اختر الفاتورة الأصلية --</option>
                {orders.map((o) => (
                  <option key={o.id} value={o.id}>{o.order_no}  {o.customer_name || o.customer_id} ({o.total_amount} {o.currency})</option>
                ))}
              </select>
            ) : (
              <input type="text" required placeholder="أدخل رقم الطلب الأصلي (مثال: ORD-000001)" className={`${inputCls} font-mono`} value={form.original_order_id} onChange={(e) => setForm({ ...form, original_order_id: e.target.value })} />
            )}
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block text-[11px] font-bold mb-1">المبلغ الصافي قبل الضريبة *</label>
              <input type="number" step="0.01" min="0.01" required dir="ltr" className={`${inputCls} font-mono`} value={form.net_amount} onChange={(e) => setForm({ ...form, net_amount: e.target.value })} />
            </div>
            <div>
              <label className="block text-[11px] font-bold mb-1">الشريحة الضريبية</label>
              <select className={inputCls} value={form.tax_category} onChange={(e) => setForm({ ...form, tax_category: e.target.value })}>
                {VAT_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label || opt.short || opt.value}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-bold mb-1">سبب الإصدار (إلزامي وفق ZATCA) *</label>
            <input type="text" required placeholder="مثال: خصم لاحق / مرتجع جزئي / رسوم تعديل إضافية" className={inputCls} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
          </div>

          <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs font-bold">
            <span>الضريبة: <strong className="font-mono text-pink-600">{fmtMoney(taxPreview)}</strong></span>
            <span>الإجمالي شامل الضريبة: <strong className="font-mono">{fmtMoney(totalPreview)}</strong></span>
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <button type="button" onClick={() => setShowCreate(false)} className="lp-crm-btn-secondary h-8 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold cursor-pointer">إلغاء</button>
            <button type="submit" disabled={submitting} className="lp-brand-cta h-8 px-5 rounded-full text-xs font-bold cursor-pointer disabled:opacity-50">
              {submitting ? 'جارٍ الترحيل...' : 'اعتماد وترحيل الإشعار'}
            </button>
          </div>
        </form>
      </AppModal>

      <TaxNotePrintModal isOpen={Boolean(printCtx)} onClose={() => setPrintCtx(null)} note={printCtx?.note} company={printCtx?.company} />
    </div>
  );
}

export default TaxNotesSection;
