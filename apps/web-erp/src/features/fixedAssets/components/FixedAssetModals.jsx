import React, { useState, useEffect } from 'react';
import { fixedAssetsAPI } from '../../../services/api/fixedAssetsApi.js';

const inputCls = 'w-full h-9 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-xs font-medium text-slate-900 dark:text-white outline-none focus:border-pink-500';
const labelCls = 'block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1';
const todayIso = () => new Date().toISOString().slice(0, 10);

export function FixedAssetModals({
  modalMode, selectedAsset, accounts = [], onClose, onCompleted, showToast
}) {
  const [busy, setBusy] = useState(false);
  const [acqForm, setAcqForm] = useState({
    name: '', category: 'ماكينات خياطة', acquisition_date: todayIso(),
    acquisition_cost: '', salvage_value: '0', useful_life_months: '36',
    payment_account_id: '', notes: '',
  });
  const [depForm, setDepForm] = useState({ period_key: todayIso().slice(0, 7), asset_id: '' });
  const [dispForm, setDispForm] = useState({ disposal_date: todayIso(), sale_proceeds: '0', receiving_account_id: '', notes: '' });

  const cashBankAccounts = (accounts || []).filter((a) => {
    const code = String(a.code || a.account_code || '');
    const cat = String(a.account_category || a.category || '').toLowerCase();
    return !a.is_group && (code.startsWith('101') || code.startsWith('102') || code === '201' || cat.includes('cash') || cat.includes('bank') || cat.includes('payable'));
  });

  useEffect(() => {
    const defAcc = cashBankAccounts[0]?.id || '';
    if (modalMode === 'acquire') {
      setAcqForm({ name: '', category: 'ماكينات خياطة', acquisition_date: todayIso(), acquisition_cost: '', salvage_value: '0', useful_life_months: '36', payment_account_id: defAcc, notes: '' });
    } else if (modalMode === 'depreciate') {
      setDepForm({ period_key: todayIso().slice(0, 7), asset_id: selectedAsset?.id || '' });
    } else if (modalMode === 'dispose') {
      setDispForm({ disposal_date: todayIso(), sale_proceeds: '0', receiving_account_id: defAcc, notes: '' });
    }
  }, [modalMode, selectedAsset]);

  if (!modalMode) return null;

  const submitAcquire = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await fixedAssetsAPI.acquire({ ...acqForm, useful_life_months: Number(acqForm.useful_life_months) });
      showToast && showToast(`تم تسجيل الأصل الثابت (${res?.data?.asset_code || ''}) وترحيل قيد الرسملة بنجاح`, 'success');
      onCompleted && onCompleted();
      onClose();
    } catch (err) { showToast && showToast(err.message, 'error'); } finally { setBusy(false); }
  };

  const submitDepreciate = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const payload = { period_key: depForm.period_key };
      if (depForm.asset_id) payload.asset_id = depForm.asset_id;
      const res = await fixedAssetsAPI.depreciate(payload);
      showToast && showToast(`تم ترحيل الإهلاك الشهري (${depForm.period_key}): ${res.posted_count || 0} أصل مرحّل، ${res.skipped_count || 0} متجاوز`, 'success');
      onCompleted && onCompleted();
      onClose();
    } catch (err) { showToast && showToast(err.message, 'error'); } finally { setBusy(false); }
  };

  const submitDispose = async (e) => {
    e.preventDefault();
    if (!selectedAsset) return;
    setBusy(true);
    try {
      const res = await fixedAssetsAPI.dispose(selectedAsset.id, dispForm);
      const gl = Number(res.gain_loss || 0);
      const glTxt = gl > 0 ? `بربح +${gl.toLocaleString('en-US')}` : (gl < 0 ? `بخسارة ${gl.toLocaleString('en-US')}` : 'بدون ربح أو خسارة');
      showToast && showToast(`تم استبعاد الأصل (${selectedAsset.asset_code}) ${glTxt} بالقيد ${res.entry_no || ''}`, 'success');
      onCompleted && onCompleted();
      onClose();
    } catch (err) { showToast && showToast(err.message, 'error'); } finally { setBusy(false); }
  };

  const previewNbv = Number(selectedAsset?.net_book_value || 0);
  const previewGainLoss = (parseFloat(dispForm.sale_proceeds) || 0) - previewNbv;

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-3" dir="rtl">
      <div className="w-full max-w-lg rounded-[24px] border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] shadow-xl overflow-hidden animate-fadeIn">
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
            {modalMode === 'acquire' && 'اقتناء وتسجيل أصل ثابت جديد (IAS 16)'}
            {modalMode === 'depreciate' && 'تشغيل الإهلاك الشهري بالقسط الثابت'}
            {modalMode === 'dispose' && `بيع / استبعاد الأصل (${selectedAsset?.asset_code || ''})`}
          </h3>
          <button type="button" onClick={onClose} className="w-7 h-7 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 font-bold cursor-pointer"></button>
        </div>

        {modalMode === 'acquire' && (
          <form onSubmit={submitAcquire} className="p-5 space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="sm:col-span-2">
                <label className={labelCls}>اسم الأصل / الماكينة *</label>
                <input required className={inputCls} placeholder="مثال: ماكينة خياطة صناعية Juki" value={acqForm.name} onChange={(e) => setAcqForm({ ...acqForm, name: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>التصنيف</label>
                <input className={inputCls} value={acqForm.category} onChange={(e) => setAcqForm({ ...acqForm, category: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>تاريخ الاقتناء *</label>
                <input type="date" required dir="ltr" className={inputCls + ' font-mono'} value={acqForm.acquisition_date} onChange={(e) => setAcqForm({ ...acqForm, acquisition_date: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>تكلفة الاقتناء (YER) *</label>
                <input type="number" step="0.01" min="0.01" required dir="ltr" className={inputCls + ' font-mono font-bold'} value={acqForm.acquisition_cost} onChange={(e) => setAcqForm({ ...acqForm, acquisition_cost: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>القيمة التخريدية (Salvage)</label>
                <input type="number" step="0.01" min="0" dir="ltr" className={inputCls + ' font-mono'} value={acqForm.salvage_value} onChange={(e) => setAcqForm({ ...acqForm, salvage_value: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>العمر الإنتاجي (بالأشهر) *</label>
                <input type="number" min="1" required dir="ltr" className={inputCls + ' font-mono'} value={acqForm.useful_life_months} onChange={(e) => setAcqForm({ ...acqForm, useful_life_months: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>حساب السداد / التمويل</label>
                <select className={inputCls} value={acqForm.payment_account_id} onChange={(e) => setAcqForm({ ...acqForm, payment_account_id: e.target.value })}>
                  {cashBankAccounts.map((a) => <option key={a.id} value={a.id}>{a.code || a.account_code} - {a.name || a.account_name}</option>)}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className={labelCls}>ملاحظات</label>
                <input className={inputCls} placeholder="رقم الفاتورة أو تفاصيل المورد..." value={acqForm.notes} onChange={(e) => setAcqForm({ ...acqForm, notes: e.target.value })} />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={onClose} className="h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-600 dark:text-slate-300 cursor-pointer">إلغاء</button>
              <button type="submit" disabled={busy} className="lp-brand-cta h-9 px-5 rounded-full text-xs font-bold text-white cursor-pointer disabled:opacity-50">{busy ? 'جاري الترحيل...' : 'تسجيل ورسملة الأصل'}</button>
            </div>
          </form>
        )}

        {modalMode === 'depreciate' && (
          <form onSubmit={submitDepreciate} className="p-5 space-y-3">
            <p className="text-xs text-slate-600 dark:text-slate-300">
              {selectedAsset ? `تشغيل الإهلاك الشهري للأصل: ${selectedAsset.asset_code}  ${selectedAsset.name}` : 'سيتم احتساب وترحيل الإهلاك الشهري لجميع الأصول النشطة المؤهلة (مع احترام سقف القيمة التخريدية ومنع التكرار).'}
            </p>
            <div>
              <label className={labelCls}>الفترة الشهرية (YYYY-MM) *</label>
              <input type="month" required dir="ltr" className={inputCls + ' font-mono'} value={depForm.period_key} onChange={(e) => setDepForm({ ...depForm, period_key: e.target.value })} />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={onClose} className="h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-600 dark:text-slate-300 cursor-pointer">إلغاء</button>
              <button type="submit" disabled={busy} className="lp-brand-cta h-9 px-5 rounded-full text-xs font-bold text-white cursor-pointer disabled:opacity-50">{busy ? 'جاري الترحيل...' : 'ترحيل قيد الإهلاك'}</button>
            </div>
          </form>
        )}

        {modalMode === 'dispose' && selectedAsset && (
          <form onSubmit={submitDispose} className="p-5 space-y-3">
            <div className="p-3 rounded-2xl bg-slate-50 dark:bg-[#0F172A] border border-slate-200 dark:border-slate-800 grid grid-cols-3 gap-2 text-center text-[11px]">
              <div><div className="text-slate-500">التكلفة</div><div className="font-mono font-bold text-slate-900 dark:text-white">{Number(selectedAsset.base_cost || 0).toLocaleString('en-US')}</div></div>
              <div><div className="text-slate-500">مجمع الإهلاك</div><div className="font-mono font-bold text-amber-600">{Number(selectedAsset.accumulated_depreciation || 0).toLocaleString('en-US')}</div></div>
              <div><div className="text-slate-500">القيمة الدفترية</div><div className="font-mono font-bold text-sky-600">{previewNbv.toLocaleString('en-US')}</div></div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className={labelCls}>تاريخ الاستبعاد / البيع *</label>
                <input type="date" required dir="ltr" className={inputCls + ' font-mono'} value={dispForm.disposal_date} onChange={(e) => setDispForm({ ...dispForm, disposal_date: e.target.value })} />
              </div>
              <div>
                <label className={labelCls}>قيمة البيع المحصّلة (0 للتخريد)</label>
                <input type="number" step="0.01" min="0" required dir="ltr" className={inputCls + ' font-mono font-bold'} value={dispForm.sale_proceeds} onChange={(e) => setDispForm({ ...dispForm, sale_proceeds: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className={labelCls}>حساب استلام المتحصلات (الصندوق / البنك)</label>
                <select className={inputCls} value={dispForm.receiving_account_id} onChange={(e) => setDispForm({ ...dispForm, receiving_account_id: e.target.value })}>
                  {cashBankAccounts.map((a) => <option key={a.id} value={a.id}>{a.code || a.account_code} - {a.name || a.account_name}</option>)}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className={labelCls}>السبب / ملاحظات الاستبعاد</label>
                <input className={inputCls} placeholder="بيع ماكينة قديمة أو تخريد..." value={dispForm.notes} onChange={(e) => setDispForm({ ...dispForm, notes: e.target.value })} />
              </div>
            </div>
            <div className={`px-3 py-2 rounded-xl text-xs font-bold flex items-center justify-between border ${previewGainLoss >= 0 ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800' : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800'}`}>
              <span>الأثر المحاسبي المتوقع ({previewGainLoss >= 0 ? 'ربح استبعاد 403' : 'خسارة استبعاد 508'}):</span>
              <span dir="ltr" className="font-mono">{previewGainLoss >= 0 ? '+' : ''}{previewGainLoss.toLocaleString('en-US', { minimumFractionDigits: 2 })} YER</span>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={onClose} className="h-9 px-4 rounded-full border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-600 dark:text-slate-300 cursor-pointer">إلغاء</button>
              <button type="submit" disabled={busy} className="h-9 px-5 rounded-full text-xs font-bold text-white bg-rose-600 hover:bg-rose-700 cursor-pointer disabled:opacity-50">{busy ? 'جاري التنفيذ...' : 'تأكيد الاستبعاد وإقفال الأصل'}</button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
export default FixedAssetModals;
