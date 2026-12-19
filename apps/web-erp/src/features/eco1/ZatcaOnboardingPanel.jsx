import React, { useState } from 'react';
import DataTable from '../../components/ui/DataTable.jsx';
import { enrollZatcaCcsid, generateZatcaCsr, promoteZatcaPcsid } from '../../services/api/eco1Api.js';

const INP = 'mt-1 w-full h-8 px-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs';

export function ZatcaOnboardingPanel({ env, setEnv, statusData, logs = [], busy, setBusy, onReload, showToast }) {
  const [csr, setCsr] = useState({
    org_identifier: '300000000000003', org_name: 'Little Princesses', org_unit: 'Main Branch',
    common_name: '', location_address: 'Riyadh', industry_category: 'Apparel Retail', invoice_type_flags: '1100',
  });
  const [otp, setOtp] = useState('');

  const handleCsr = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await generateZatcaCsr({ ...csr, environment: env });
      if (showToast) showToast('تم توليد شهادة CSR وتشفير المفتاح الخاص في الخزنة بنجاح');
      await onReload();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر توليد CSR', 'error');
    } finally { setBusy(false); }
  };

  const handleCcsid = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await enrollZatcaCcsid({ environment: env, otp });
      if (showToast) showToast('تم تسجيل شهادة الامتثال CCSID بنجاح');
      setOtp('');
      await onReload();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر تسجيل CCSID', 'error');
    } finally { setBusy(false); }
  };

  const handlePcsid = async () => {
    setBusy(true);
    try {
      await promoteZatcaPcsid({ environment: env });
      if (showToast) showToast('تمت الترقية إلى شهادة الإنتاج PCSID بنجاح');
      await onReload();
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر الترقية إلى PCSID', 'error');
    } finally { setBusy(false); }
  };

  const creds = Array.isArray(statusData?.credentials) ? statusData.credentials : (statusData?.environment ? [statusData] : []);
  const activeCred = creds.find((c) => c.environment === env) || creds[0] || null;

  const logCols = [
    { key: 'environment', header: 'البيئة', mono: true },
    { key: 'operation', header: 'العملية', mono: true },
    { key: 'http_status', header: 'HTTP', numeric: true },
    { key: 'outcome', header: 'النتيجة', mono: true },
    { key: 'created_at', header: 'التوقيت', mono: true },
  ];

  return (
    <div className="space-y-3" dir="rtl">
      <div className="flex flex-wrap items-center justify-between gap-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 text-xs">
        <div className="flex items-center gap-2">
          <span className="font-bold">بيئة ZATCA:</span>
          <select value={env} onChange={(e) => setEnv(e.target.value)} className="h-8 px-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-xs">
            <option value="sandbox">sandbox</option>
            <option value="simulation">simulation</option>
            <option value="production">production</option>
          </select>
        </div>
        <div className="flex flex-wrap items-center gap-3 font-bold">
          <span>الحالة: <span className="font-mono text-rose-700 dark:text-pink-300">{activeCred?.status || 'NOT_CONFIGURED'}</span></span>
          {activeCred?.egs_serial_number && <span className="font-mono text-[11px] text-slate-500">EGS: {activeCred.egs_serial_number}</span>}
        </div>
      </div>

      <form onSubmit={handleCsr} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 space-y-2">
        <div className="text-xs font-extrabold text-slate-800 dark:text-slate-100">1. توليد طلب الشهادة CSR + مفتاح secp256k1</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 items-end text-[11px] font-bold">
          <label>الرقم الضريبي (15 رقم)<input value={csr.org_identifier} onChange={(e) => setCsr({ ...csr, org_identifier: e.target.value })} className={`${INP} font-mono`} required /></label>
          <label>اسم المنشأة<input value={csr.org_name} onChange={(e) => setCsr({ ...csr, org_name: e.target.value })} className={INP} required /></label>
          <label>الفرع<input value={csr.org_unit} onChange={(e) => setCsr({ ...csr, org_unit: e.target.value })} className={INP} /></label>
          <label>المدينة<input value={csr.location_address} onChange={(e) => setCsr({ ...csr, location_address: e.target.value })} className={INP} /></label>
          <label>النشاط<input value={csr.industry_category} onChange={(e) => setCsr({ ...csr, industry_category: e.target.value })} className={INP} /></label>
          <label>أنواع الفواتير<input value={csr.invoice_type_flags} onChange={(e) => setCsr({ ...csr, invoice_type_flags: e.target.value })} className={`${INP} font-mono`} /></label>
          <label>Common Name<input value={csr.common_name} onChange={(e) => setCsr({ ...csr, common_name: e.target.value })} placeholder="تلقائي" className={`${INP} font-mono`} /></label>
          <button type="submit" disabled={busy} className="h-8 px-3 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white cursor-pointer disabled:opacity-50">توليد CSR</button>
        </div>
      </form>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <form onSubmit={handleCcsid} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 flex items-end gap-2 text-[11px] font-bold">
          <label className="flex-1">2. رمز OTP من بوابة فاتورة لتفعيل CCSID
            <input value={otp} onChange={(e) => setOtp(e.target.value)} placeholder="123345" className={`${INP} font-mono`} required />
          </label>
          <button type="submit" disabled={busy} className="h-8 px-4 rounded-lg text-xs font-bold bg-sky-600 hover:bg-sky-700 text-white cursor-pointer disabled:opacity-50">تفعيل CCSID</button>
        </form>
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3 flex items-center justify-between gap-2 text-xs">
          <span className="font-bold text-slate-700 dark:text-slate-200">3. الترقية إلى شهادة الإنتاج الرسمية (PCSID)</span>
          <button type="button" disabled={busy} onClick={handlePcsid} className="h-8 px-4 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer disabled:opacity-50">ترقية إلى PCSID</button>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-x-auto">
        <DataTable columns={logCols} rows={logs} rowKey="id" emptyMessage="لا توجد سجلات اتصال ببوابة ZATCA بعد" />
      </div>
    </div>
  );
}

export default ZatcaOnboardingPanel;
