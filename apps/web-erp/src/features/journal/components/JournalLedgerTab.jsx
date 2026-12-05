import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';
import { JournalUtils } from '../utils/journalUtils.js';

// src/features/journal/components/JournalLedgerTab.jsx
// General Ledger tab: account filter bar + grouped account cards with transactions table

export function JournalLedgerTab({ postingAccounts, ledgerAccount, setLedgerAccount, ledgerDateRange, setLedgerDateRange, ledgerSearch, setLedgerSearch, groupedLedgerAccounts, isLedgerLoading }) {
  const ju = JournalUtils || {};
  const inputCls = ju.inputCls || "w-full h-10 px-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white text-slate-900 dark:text-white text-xs font-semibold focus:border-[#8F2A87] outline-none transition";
  const labelCls = ju.labelCls || "block text-[11px] font-bold text-slate-500 dark:text-slate-400 mb-1.5";
  const accountsList = Array.isArray(postingAccounts) ? postingAccounts : [];

  return (
    <div className="space-y-2.5">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4 space-y-3">
        {/* رأس القسم */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pb-3 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <span className="text-xl">📖</span>
            <div>
              <h3 className="font-bold text-sm text-slate-900 dark:text-white">دفتر الأستاذ العام (General Ledger)</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">عرض وتتبع الحركات والرصيد التراكمي لكل حساب</p>
            </div>
          </div>
          <button onClick={() => window.print()} className="px-4 py-2 bg-slate-50 dark:bg-[#0F172A] hover:bg-[#E8E5EA] text-slate-900 dark:text-white border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-bold flex items-center gap-1.5 cursor-pointer">
            🖨️ <span>طباعة كشف الأستاذ</span>
          </button>
        </div>

        {/* فلاتر الحسابات والتواريخ - تظل دائماً ظاهرة ومتاحة للمستخدم في أعلى الشاشة */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
          <div>
            <label className={labelCls}>اختر الحساب لدفتر الأستاذ (Account Selector)</label>
            <select
              value={ledgerAccount || 'ALL'}
              onChange={e => setLedgerAccount(e.target.value)}
              className={`${inputCls} font-bold text-fuchsia-700 dark:text-pink-300 cursor-pointer`}
            >
              <option value="ALL">-- جميع الحسابات (دفتر أستاذ شامل) --</option>
              {accountsList.map(a => {
                const code = a.code || a.acc_code || a.id;
                const rawName = a.name || a.account_name || a.acc_name || '';
                const name = (rawName && !rawName.includes('???')) ? rawName : (a.name_en || code);
                return <option key={code} value={code}>{code} - {name}</option>;
              })}
            </select>
          </div>
          <div>
            <label className={labelCls}>من تاريخ</label>
            <input type="date" lang="en-GB" dir="ltr" value={ledgerDateRange.start} onChange={e => setLedgerDateRange({...ledgerDateRange, start: e.target.value})} className={inputCls + " font-mono text-center tabular-nums"} />
          </div>
          <div>
            <label className={labelCls}>إلى تاريخ</label>
            <input type="date" lang="en-GB" dir="ltr" value={ledgerDateRange.end} onChange={e => setLedgerDateRange({...ledgerDateRange, end: e.target.value})} className={inputCls + " font-mono text-center tabular-nums"} />
          </div>
        </div>

        {/* شريط مؤشر التحميل المؤقت - يتوقف فوراً فور اكتمال الجلب دون حجب القائمة */}
        {isLedgerLoading && (
          <div className="py-2.5 px-4 bg-rose-50 dark:bg-pink-950/60/60 border border-[#8F2A87]/20 rounded-xl text-center text-fuchsia-700 dark:text-pink-300 text-xs font-bold flex items-center justify-center gap-2">
            <span className="animate-spin text-base">⏳</span>
            <span>جاري استرجاع قيود دفتر الأستاذ العام من السيرفر وقاعدة البيانات...</span>
          </div>
        )}

        {/* بطاقات الحسابات */}
        {!isLedgerLoading && groupedLedgerAccounts.length === 0 ? (
          <div className="text-center py-12 text-slate-500 dark:text-slate-400 text-xs font-medium">لا توجد حركات في دفتر الأستاذ للفترة أو الحساب المختار 📖</div>
        ) : (
          <div className="space-y-2.5">
            {groupedLedgerAccounts.map(accGroup => (
              <div key={accGroup.account_code} className="rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden bg-white dark:bg-[#111C38] shadow-xs">
                <div className="bg-slate-50 dark:bg-[#0F172A] px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-fuchsia-600 dark:bg-pink-500" />
                    <h4 className="font-bold text-xs sm:text-sm text-slate-900 dark:text-white">
                      حساب: <span className="font-mono text-fuchsia-700 dark:text-pink-300 font-bold">{accGroup.account_code}</span> - {accGroup.account_name}
                    </h4>
                    <span className={`text-[11px] px-2.5 py-0.5 rounded-full font-bold ${accGroup.account_nature === 'credit' ? 'bg-rose-50 dark:bg-pink-950/60 text-fuchsia-700 dark:text-pink-300' : 'bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400'}`}>
                      طبيعة: {accGroup.account_nature === 'credit' ? 'دائن' : 'مدين'}
                    </span>
                  </div>
                  <div className="text-left font-mono font-bold text-xs">
                    <span className="text-slate-500 dark:text-slate-400 ml-1.5 font-sans">الرصيد التراكمي:</span>
                    <span className={accGroup.final_balance_base >= 0 ? 'text-teal-700 dark:text-teal-400' : 'text-[#D64545]'}>
                      {accGroup.final_balance_base.toLocaleString('en-US',{minimumFractionDigits:2})} YER ﷼
                    </span>
                  </div>
                </div>
                <DataTable
                  variant="dense"
                  wrapperClassName="overflow-x-auto"
                  tableClassName="w-full text-xs table-fixed border-collapse"
                  theadClassName=""
                  theadRowClassName="bg-white text-slate-500 dark:text-slate-400 font-bold border-b border-slate-200 dark:border-slate-800"
                  thClassName="px-3.5 py-3"
                  tbodyClassName="divide-y divide-slate-200/70 dark:divide-slate-800"
                  rowClassName="hover:bg-slate-50 dark:bg-[#0F172A] transition-colors border-b border-slate-200 dark:border-slate-800/60"
                  tdClassName="px-3.5 py-2.5"
                  rows={accGroup.rows}
                  rowKey="id"
                  columns={[
                    { key: 'entry', header: 'التاريخ ورقم القيد', align: 'right', headerClassName: 'w-[20%]', render: (r) => (<><div className="font-mono text-slate-500 dark:text-slate-400 text-[11px] tabular-nums flex items-center gap-1"><span>📅</span><span>{r.date}</span></div><div className="font-mono font-bold text-xs text-fuchsia-700 dark:text-pink-300 mt-0.5 truncate">{r.entry_no}</div></>) },
                    { key: 'notes', header: 'البيان', align: 'right', headerClassName: 'w-[30%]', render: (r) => <div className="font-medium text-slate-900 dark:text-white text-xs truncate">{r.notes || '—'}</div> },
                    { key: 'currency', header: 'العملة وسعر الصرف', align: 'left', headerClassName: 'w-[15%]', render: (r) => { const origVal = r.debit_orig > 0 ? r.debit_orig : (r.credit_orig > 0 ? r.credit_orig : 0); return (<><div className="font-mono font-bold text-xs text-slate-900 dark:text-white tabular-nums">{origVal.toLocaleString('en-US', { minimumFractionDigits: 2 })} <span className="text-[10px] text-slate-500 dark:text-slate-400 font-normal">{r.currency}</span></div><div className="text-[10.5px] font-mono text-slate-500 dark:text-slate-400 mt-0.5">سعر: {r.exchange_rate > 1 ? r.exchange_rate.toLocaleString('en-US') : '1.0'}</div></>); } },
                    { key: 'dc', header: 'مدين / دائن (YER)', align: 'left', headerClassName: 'w-[20%]', render: (r) => (<><div className="flex items-center gap-2"><span className="text-[10.5px] font-bold text-teal-700 dark:text-teal-400 bg-sky-50 dark:bg-sky-950/50 px-1.5 py-0.5 rounded">مدين</span><span className="font-mono font-bold text-xs text-teal-700 dark:text-teal-400 tabular-nums">{r.debit_base > 0 ? r.debit_base.toLocaleString('en-US', { minimumFractionDigits: 2 }) : '0.00'}</span></div><div className="flex items-center gap-2 mt-1"><span className="text-[10.5px] font-bold text-[#D64545] bg-rose-50 px-1.5 py-0.5 rounded">دائن</span><span className="font-mono font-bold text-xs text-[#D64545] tabular-nums">{r.credit_base > 0 ? r.credit_base.toLocaleString('en-US', { minimumFractionDigits: 2 }) : '0.00'}</span></div></>) },
                    { key: 'running', header: 'الرصيد التراكمي', align: 'left', headerClassName: 'w-[15%]', render: (r) => { const isForeignRow = r.currency && !String(r.currency).includes('YER'); return (<><div className={`font-mono font-extrabold text-xs tabular-nums ${r.running_balance_base >= 0 ? 'text-teal-700 dark:text-teal-400' : 'text-[#D64545]'}`}>{isForeignRow ? `${r.running_balance_orig.toLocaleString('en-US', { minimumFractionDigits: 2 })} ${r.currency}` : r.running_balance_base.toLocaleString('en-US', { minimumFractionDigits: 2 })}</div><div className="text-[10px] text-slate-500 dark:text-slate-400 font-sans mt-0.5">YER ﷼</div></>); } },
                  ]}
                />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default JournalLedgerTab;
