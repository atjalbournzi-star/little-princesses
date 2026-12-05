import React, { useState } from 'react';
import { chequesAPI } from '../../../services/api/treasuryOpsApi.js';
import { TODAY_STR_ISO } from '../../../config/constants.js';

const STATUS_META = {
  Received: { label: 'بالخزينة (103.01)', cls: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-500/10 dark:text-sky-300 dark:border-sky-800' },
  Deposited: { label: 'برسم التحصيل (103.02)', cls: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-800' },
  Cleared: { label: 'محصّل بالبنك', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' },
  Bounced: { label: 'مرتد / مرفوض', cls: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-800' },
};

const inp = 'w-full h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs outline-none focus:border-pink-500';
const lbl = 'block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1';

export function ChequesPanel({ cheques = [], customers = [], bankAccounts = [], onRefresh, showToast }) {
  const [filterSt, setFilterSt] = useState('all');
  const [showForm, setShowForm] = useState(false);
  const [busyId, setBusyId] = useState('');
  const [depBankMap, setDepBankMap] = useState({});
  const [form, setForm] = useState({
    cheque_number: '', customer_id: '', drawer_name: '', bank_name: 'بنك اليمن والكويت',
    amount: '', currency: 'YER', issue_date: TODAY_STR_ISO, due_date: TODAY_STR_ISO, notes: '',
  });

  const rows = filterSt === 'all' ? cheques : cheques.filter((c) => c.status === filterSt);

  const handleReceive = async (e) => {
    e.preventDefault();
    setBusyId('NEW');
    try {
      await chequesAPI.receive({ ...form, amount: Number(form.amount) });
      showToast && showToast('تم استلام الشيك وترحيل قيد أوراق القبض (103.01) بنجاح ');
      setShowForm(false);
      setForm({ cheque_number: '', customer_id: '', drawer_name: '', bank_name: 'بنك اليمن والكويت', amount: '', currency: 'YER', issue_date: TODAY_STR_ISO, due_date: TODAY_STR_ISO, notes: '' });
      await onRefresh();
    } catch (err) {
      showToast && showToast(err.message || 'تعذر استلام الشيك', 'error');
    } finally { setBusyId(''); }
  };

  const runAction = async (chq, action) => {
    setBusyId(chq.id);
    try {
      if (action === 'deposit') {
        const bankId = depBankMap[chq.id] || bankAccounts[0]?.id || '';
        if (!bankId) throw new Error('يرجى اختيار حساب البنك للإيداع');
        await chequesAPI.deposit(chq.id, { bank_account_id: bankId, deposit_date: TODAY_STR_ISO });
        showToast && showToast(`تم إيداع الشيك ${chq.cheque_no} برسم التحصيل (103.02) `);
      } else if (action === 'clear') {
        await chequesAPI.clear(chq.id, { cleared_date: TODAY_STR_ISO });
        showToast && showToast(`تم تحصيل الشيك ${chq.cheque_no} وإضافته لرصيد البنك `);
      } else if (action === 'bounce') {
        const reason = window.prompt('سبب ارتداد / رفض الشيك:', 'عدم كفاية الرصيد');
        if (reason === null) { setBusyId(''); return; }
        await chequesAPI.bounce(chq.id, { bounced_date: TODAY_STR_ISO, reason: reason.trim() || 'ارتداد شيك مرفوض' });
        showToast && showToast(`تم تسجيل ارتداد الشيك ${chq.cheque_no} وإعادة مديونية العميل `);
      }
      await onRefresh();
    } catch (err) {
      showToast && showToast(err.message || 'تعذر تنفيذ العملية', 'error');
    } finally { setBusyId(''); }
  };

  return (
    <div className="space-y-3 animate-fadeIn">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {[['all', 'الكل'], ['Received', 'بالخزينة'], ['Deposited', 'برسم التحصيل'], ['Cleared', 'محصّلة'], ['Bounced', 'مرتدة']].map(([k, txt]) => (
            <button key={k} type="button" onClick={() => setFilterSt(k)} className={`h-7 px-3 rounded-full text-[11px] font-bold border cursor-pointer transition ${filterSt === k ? 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-pink-600 dark:text-white dark:border-pink-500' : 'bg-white dark:bg-[#111C38] text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'}`}>{txt}</button>
          ))}
        </div>
        <button type="button" onClick={() => setShowForm((v) => !v)} className="h-8 px-3.5 rounded-xl lp-brand-cta text-xs font-bold cursor-pointer">
          {showForm ? 'إغلاق النموذج' : '+ استلام شيك جديد'}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleReceive} className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] p-4 space-y-3">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div><label className={lbl}>رقم الشيك الورقي *</label><input required className={inp + ' font-mono'} dir="ltr" value={form.cheque_number} onChange={(e) => setForm((p) => ({ ...p, cheque_number: e.target.value }))} placeholder="CHK-10025" /></div>
            <div>
              <label className={lbl}>العميل (اختياري لربط الذمة)</label>
              <select className={inp} value={form.customer_id} onChange={(e) => { const c = customers.find((x) => x.id === e.target.value); setForm((p) => ({ ...p, customer_id: e.target.value, drawer_name: c ? c.name : p.drawer_name })); }}>
                <option value=""> عميل / ساحب مباشر </option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div><label className={lbl}>اسم الساحب *</label><input required className={inp} value={form.drawer_name} onChange={(e) => setForm((p) => ({ ...p, drawer_name: e.target.value }))} /></div>
            <div><label className={lbl}>البنك المسحوب عليه *</label><input required className={inp} value={form.bank_name} onChange={(e) => setForm((p) => ({ ...p, bank_name: e.target.value }))} /></div>
            <div><label className={lbl}>المبلغ *</label><input type="number" step="0.01" min="0.01" required dir="ltr" className={inp + ' font-mono font-bold'} value={form.amount} onChange={(e) => setForm((p) => ({ ...p, amount: e.target.value }))} /></div>
            <div>
              <label className={lbl}>العملة</label>
              <select className={inp} value={form.currency} onChange={(e) => setForm((p) => ({ ...p, currency: e.target.value }))}>
                <option value="YER">YER</option><option value="SAR">SAR</option><option value="USD">USD</option>
              </select>
            </div>
            <div><label className={lbl}>تاريخ التحرير</label><input type="date" dir="ltr" className={inp + ' font-mono'} value={form.issue_date} onChange={(e) => setForm((p) => ({ ...p, issue_date: e.target.value }))} /></div>
            <div><label className={lbl}>تاريخ الاستحقاق</label><input type="date" dir="ltr" className={inp + ' font-mono'} value={form.due_date} onChange={(e) => setForm((p) => ({ ...p, due_date: e.target.value }))} /></div>
          </div>
          <div className="flex items-center gap-2">
            <input className={inp} placeholder="ملاحظات الشيك (اختياري)" value={form.notes} onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))} />
            <button type="submit" disabled={busyId === 'NEW'} className="h-8 px-4 rounded-xl bg-pink-600 hover:bg-pink-700 text-white text-xs font-bold shrink-0 cursor-pointer disabled:opacity-50">
              {busyId === 'NEW' ? 'جاري الترحيل...' : 'حفظ وترحيل القيد'}
            </button>
          </div>
        </form>
      )}

      <div className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] overflow-x-auto">
        <table className="w-full text-[11.5px] text-right border-collapse">
          <thead>
            <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
              <th className="px-3 py-2">رقم الحافظة</th><th className="px-3 py-2">الورقي</th><th className="px-3 py-2">الساحب / العميل</th>
              <th className="px-3 py-2">البنك</th><th className="px-3 py-2 text-left font-mono">المبلغ</th>
              <th className="px-3 py-2 text-center">الاستحقاق</th><th className="px-3 py-2 text-center">الحالة</th><th className="px-3 py-2 text-center">إجراءات الدورة</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80">
            {rows.length === 0 ? (
              <tr><td colSpan="8" className="text-center py-8 text-slate-400 font-bold">لا توجد شيكات مسجلة ضمن هذا التصنيف</td></tr>
            ) : rows.map((c) => {
              const meta = STATUS_META[c.status] || STATUS_META.Received;
              return (
                <tr key={c.id} className="h-10 hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40">
                  <td className="px-3 py-1.5 font-mono font-bold text-pink-600 dark:text-pink-400">{c.cheque_no}</td>
                  <td className="px-3 py-1.5 font-mono">{c.cheque_number}</td>
                  <td className="px-3 py-1.5 font-bold text-slate-900 dark:text-white">{c.drawer_name}</td>
                  <td className="px-3 py-1.5 text-slate-600 dark:text-slate-300">{c.bank_account_name || c.bank_name}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-extrabold tabular-nums">{Number(c.amount || 0).toLocaleString('en-US')} {c.currency}</td>
                  <td className="px-3 py-1.5 text-center font-mono text-slate-500">{c.due_date}</td>
                  <td className="px-3 py-1.5 text-center"><span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${meta.cls}`}>{meta.label}</span></td>
                  <td className="px-3 py-1.5 text-center whitespace-nowrap">
                    {c.status === 'Received' && (
                      <div className="inline-flex items-center gap-1">
                        <select className="h-7 px-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-[10.5px]" value={depBankMap[c.id] || bankAccounts[0]?.id || ''} onChange={(e) => setDepBankMap((p) => ({ ...p, [c.id]: e.target.value }))}>
                          {bankAccounts.map((b) => <option key={b.id} value={b.id}>{b.account_name || b.name}</option>)}
                        </select>
                        <button type="button" disabled={busyId === c.id} onClick={() => runAction(c, 'deposit')} className="h-7 px-2 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-[10.5px] font-bold cursor-pointer">إيداع</button>
                        <button type="button" disabled={busyId === c.id} onClick={() => runAction(c, 'bounce')} className="h-7 px-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-[10.5px] font-bold cursor-pointer">ارتداد</button>
                      </div>
                    )}
                    {c.status === 'Deposited' && (
                      <div className="inline-flex items-center gap-1">
                        <button type="button" disabled={busyId === c.id} onClick={() => runAction(c, 'clear')} className="h-7 px-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-[10.5px] font-bold cursor-pointer">تحصيل</button>
                        <button type="button" disabled={busyId === c.id} onClick={() => runAction(c, 'bounce')} className="h-7 px-2.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-[10.5px] font-bold cursor-pointer">ارتداد</button>
                      </div>
                    )}
                    {(c.status === 'Cleared' || c.status === 'Bounced') && (
                      <span className="text-[10px] font-bold text-slate-400">{c.status === 'Bounced' && c.bounce_reason ? c.bounce_reason : 'مقفل نهائياً'}</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default ChequesPanel;