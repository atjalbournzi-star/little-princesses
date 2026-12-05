import React, { useState, useMemo } from 'react';
import { bankReconAPI } from '../../../services/api/treasuryOpsApi.js';
import { TODAY_STR_ISO } from '../../../config/constants.js';

const inp = 'w-full h-8 px-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0F172A] text-slate-900 dark:text-white text-xs outline-none focus:border-pink-500';
const lbl = 'block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1';
const emptyLine = () => ({ line_date: TODAY_STR_ISO, description: '', reference: '', dir: 'credit', amount: '', line_type: 'Transaction' });

export function BankReconPanel({ reconciliations = [], bankAccounts = [], onRefresh, showToast }) {
  const [showImport, setShowImport] = useState(false);
  const [busyId, setBusyId] = useState('');
  const [expandedId, setExpandedId] = useState('');
  const [bankId, setBankId] = useState(bankAccounts[0]?.id || 'ACC-102-1');
  const [stmtDate, setStmtDate] = useState(TODAY_STR_ISO);
  const [openBal, setOpenBal] = useState('0');
  const [lines, setLines] = useState([emptyLine()]);

  const calcClosing = useMemo(() => {
    const start = parseFloat(openBal) || 0;
    return lines.reduce((acc, ln) => {
      const a = parseFloat(ln.amount) || 0;
      return ln.dir === 'credit' ? acc + a : acc - a;
    }, start);
  }, [openBal, lines]);

  const updateLine = (idx, field, val) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, [field]: val } : r)));

  const handleImport = async (e) => {
    e.preventDefault();
    setBusyId('IMPORT');
    try {
      const payloadLines = lines.filter((l) => (parseFloat(l.amount) || 0) > 0).map((l) => ({
        line_date: l.line_date || stmtDate,
        description: l.description.trim() || (l.line_type === 'Bank_Fee' ? 'عمولة بنكية' : 'حركة كشف بنكي'),
        reference: l.reference.trim(),
        line_type: l.line_type,
        credit: l.dir === 'credit' ? Number(l.amount) : 0,
        debit: l.dir === 'debit' ? Number(l.amount) : 0,
      }));
      if (payloadLines.length === 0) throw new Error('أدخل حركة واحدة على الأقل بمبلغ أكبر من الصفر');
      const res = await bankReconAPI.importStatement({
        bank_account_id: bankId || bankAccounts[0]?.id,
        statement_date: stmtDate,
        opening_statement_balance: Number(openBal) || 0,
        closing_statement_balance: Number(calcClosing.toFixed(4)),
        lines: payloadLines,
      });
      showToast && showToast(`تم استيراد كشف البنك (${res.recon_no}) بنجاح `);
      setShowImport(false);
      setLines([emptyLine()]);
      setExpandedId(res.id || '');
      await onRefresh();
    } catch (err) {
      showToast && showToast(err.message || 'تعذر استيراد كشف البنك', 'error');
    } finally { setBusyId(''); }
  };

  const handleReconcile = async (rec) => {
    setBusyId(rec.id);
    try {
      const res = await bankReconAPI.reconcile(rec.id, {});
      showToast && showToast(
        res.status === 'Reconciled'
          ? `تمت المطابقة البنكية (${rec.recon_no}) بفارق 0.00 وترحيل العمولات تلقائياً `
          : `تمت المطابقة الجزئية (${rec.recon_no})  الفرق المتبقي: ${Number(res.difference || 0).toLocaleString('en-US')}`,
        res.status === 'Reconciled' ? 'success' : 'error',
      );
      await onRefresh();
    } catch (err) {
      showToast && showToast(err.message || 'تعذر تنفيذ المطابقة', 'error');
    } finally { setBusyId(''); }
  };

  return (
    <div className="space-y-3 animate-fadeIn">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-bold text-slate-600 dark:text-slate-300">كشوف الحسابات البنكية والمطابقة التلقائية مع الأستاذ والعمولات (509)</span>
        <button type="button" onClick={() => setShowImport((v) => !v)} className="h-8 px-3.5 rounded-xl lp-brand-cta text-xs font-bold cursor-pointer">
          {showImport ? 'إغلاق الاستيراد' : '+ استيراد كشف حساب بنكي'}
        </button>
      </div>

      {showImport && (
        <form onSubmit={handleImport} className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] p-4 space-y-3">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div>
              <label className={lbl}>حساب البنك (102.x) *</label>
              <select className={inp} value={bankId} onChange={(e) => setBankId(e.target.value)}>
                {bankAccounts.map((b) => <option key={b.id} value={b.id}>{b.code || b.account_code} - {b.account_name || b.name}</option>)}
              </select>
            </div>
            <div><label className={lbl}>تاريخ الكشف *</label><input type="date" dir="ltr" required className={inp + ' font-mono'} value={stmtDate} onChange={(e) => setStmtDate(e.target.value)} /></div>
            <div><label className={lbl}>رصيد أول الكشف</label><input type="number" step="0.01" dir="ltr" className={inp + ' font-mono font-bold'} value={openBal} onChange={(e) => setOpenBal(e.target.value)} /></div>
            <div><label className={lbl}>الرصيد الختامي (محسوب)</label><input readOnly dir="ltr" className={inp + ' font-mono font-extrabold text-emerald-600 dark:text-emerald-400 bg-slate-50 dark:bg-slate-900'} value={calcClosing.toFixed(2)} /></div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold text-slate-600 dark:text-slate-300">حركات كشف البنك</span>
              <button type="button" onClick={() => setLines((p) => [...p, emptyLine()])} className="text-[11px] font-bold text-pink-600 dark:text-pink-400 cursor-pointer">+ إضافة سطر</button>
            </div>
            {lines.map((ln, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-1.5 items-center">
                <input type="date" dir="ltr" className={inp + ' col-span-2 font-mono'} value={ln.line_date} onChange={(e) => updateLine(idx, 'line_date', e.target.value)} />
                <input className={inp + ' col-span-3'} placeholder="البيان (مثلاً: عمولة إدارة حساب)" value={ln.description} onChange={(e) => updateLine(idx, 'description', e.target.value)} />
                <select className={inp + ' col-span-2'} value={ln.line_type} onChange={(e) => updateLine(idx, 'line_type', e.target.value)}>
                  <option value="Transaction">حركة عادية</option>
                  <option value="Bank_Fee">عمولة بنكية (509)</option>
                  <option value="Bank_Interest">عائد بنكي</option>
                </select>
                <select className={inp + ' col-span-2'} value={ln.dir} onChange={(e) => updateLine(idx, 'dir', e.target.value)}>
                  <option value="credit">إيداع (+)</option>
                  <option value="debit">سحب / خصم (-)</option>
                </select>
                <input type="number" step="0.01" min="0" dir="ltr" placeholder="المبلغ" className={inp + ' col-span-2 font-mono font-bold'} value={ln.amount} onChange={(e) => updateLine(idx, 'amount', e.target.value)} />
                <button type="button" onClick={() => setLines((p) => (p.length > 1 ? p.filter((_, i) => i !== idx) : p))} className="col-span-1 h-8 rounded-lg bg-rose-50 dark:bg-rose-950/40 text-rose-600 text-xs font-bold cursor-pointer"></button>
              </div>
            ))}
          </div>
          <div className="flex justify-end">
            <button type="submit" disabled={busyId === 'IMPORT'} className="h-8 px-4 rounded-xl bg-pink-600 hover:bg-pink-700 text-white text-xs font-bold cursor-pointer disabled:opacity-50">
              {busyId === 'IMPORT' ? 'جاري الاستيراد...' : 'استيراد الكشف البنكي'}
            </button>
          </div>
        </form>
      )}

      <div className="lp-crm-portal-card rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#111C38] overflow-x-auto">
        <table className="w-full text-[11.5px] text-right border-collapse">
          <thead>
            <tr className="h-9 bg-slate-50/80 dark:bg-[#0F172A] text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-800">
              <th className="px-3 py-2">رقم التسوية</th><th className="px-3 py-2">البنك</th><th className="px-3 py-2 text-center">تاريخ الكشف</th>
              <th className="px-3 py-2 text-left font-mono">رصيد الكشف</th><th className="px-3 py-2 text-left font-mono">الرصيد الدفتري</th>
              <th className="px-3 py-2 text-left font-mono">بالطريق / عمولات</th><th className="px-3 py-2 text-left font-mono">الفرق</th>
              <th className="px-3 py-2 text-center">الحالة</th><th className="px-3 py-2 text-center">الإجراء</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/80">
            {reconciliations.length === 0 ? (
              <tr><td colSpan="9" className="text-center py-8 text-slate-400 font-bold">لا توجد تسويات بنكية مستوردة بعد</td></tr>
            ) : reconciliations.map((r) => (
              <React.Fragment key={r.id}>
                <tr className="h-10 hover:bg-fuchsia-50/30 dark:hover:bg-slate-800/40">
                  <td className="px-3 py-1.5 font-mono font-bold text-pink-600 dark:text-pink-400 cursor-pointer underline" onClick={() => setExpandedId(expandedId === r.id ? '' : r.id)}>{r.recon_no}</td>
                  <td className="px-3 py-1.5 font-bold">{r.bank_account_name || r.bank_account_id}</td>
                  <td className="px-3 py-1.5 text-center font-mono text-slate-500">{r.statement_date}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold tabular-nums">{Number(r.closing_statement_balance || 0).toLocaleString('en-US')}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono font-bold tabular-nums">{Number(r.book_balance_after || 0).toLocaleString('en-US')}</td>
                  <td dir="ltr" className="px-3 py-1.5 text-left font-mono text-[10.5px] tabular-nums">DIT: {Number(r.deposits_in_transit || 0).toLocaleString('en-US')} | Adj: {Number(r.adjustments_total || 0).toLocaleString('en-US')}</td>
                  <td dir="ltr" className={`px-3 py-1.5 text-left font-mono font-extrabold tabular-nums ${Math.abs(r.difference || 0) < 0.01 ? 'text-emerald-600' : 'text-rose-600'}`}>{Number(r.difference || 0).toLocaleString('en-US')}</td>
                  <td className="px-3 py-1.5 text-center"><span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${r.status === 'Reconciled' ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-800'}`}>{r.status === 'Reconciled' ? 'مطابق ومقفل' : 'مسودة'}</span></td>
                  <td className="px-3 py-1.5 text-center">
                    {r.status !== 'Reconciled' ? (
                      <button type="button" disabled={busyId === r.id} onClick={() => handleReconcile(r)} className="h-7 px-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-[10.5px] font-bold cursor-pointer">مطابقة وترحيل</button>
                    ) : <span className="text-[10px] font-bold text-slate-400">معتمد ({r.matched_count})</span>}
                  </td>
                </tr>
                {expandedId === r.id && Array.isArray(r.lines) && (
                  <tr className="bg-slate-50/70 dark:bg-slate-900/50">
                    <td colSpan="9" className="p-3">
                      <div className="space-y-1 text-[11px]">
                        {r.lines.map((ln) => (
                          <div key={ln.id} className="flex flex-wrap items-center justify-between gap-2 px-2.5 py-1 rounded-lg bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800">
                            <span className="font-mono text-slate-500">{ln.line_date}</span>
                            <span className="font-bold flex-1">{ln.description}</span>
                            <span className="font-mono">{ln.line_type}</span>
                            <span dir="ltr" className="font-mono font-bold">{ln.credit_amount > 0 ? `+${Number(ln.credit_amount).toLocaleString('en-US')}` : `-${Number(ln.debit_amount).toLocaleString('en-US')}`}</span>
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 dark:bg-slate-800">{ln.match_status}</span>
                          </div>
                        ))}
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default BankReconPanel;