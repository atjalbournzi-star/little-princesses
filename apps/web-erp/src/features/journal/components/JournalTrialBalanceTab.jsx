import React from 'react';
import DataTable from '../../../components/ui/DataTable.jsx';

// src/features/journal/components/JournalTrialBalanceTab.jsx
// Trial Balance tab: standard 5-column accounting table with totals footer

const fmtYer = (v) => `${(Number(v) || 0).toLocaleString('en-US', { minimumFractionDigits: 2 })} YER`;

const COLUMNS = [
  {
    key: 'account',
    header: 'كود واسم الحساب',
    align: 'right',
    nowrap: true,
    headerClassName: 'w-[28%]',
    render: (r) => (
      <>
        <div className="font-bold text-xs text-slate-900 dark:text-white truncate">
          <span className="font-mono font-bold text-fuchsia-700 dark:text-pink-300 ml-1.5">{r.code}</span>
          <span>{r.name}</span>
        </div>
        <div className="mt-1 flex items-center gap-1.5">
          <span className="text-[10px] px-2 py-0.5 rounded-md bg-slate-50 dark:bg-[#0F172A] border border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 font-medium inline-block">{r.type}</span>
          <span className={`text-[10px] px-2 py-0.5 rounded-md font-bold ${r.isCredit ? 'bg-rose-50 dark:bg-pink-950/60 text-fuchsia-700 dark:text-pink-300' : 'bg-sky-50 dark:bg-sky-950/50 text-teal-700 dark:text-teal-400'}`}>
            {r.isCredit ? 'دائن' : 'مدين'}
          </span>
        </div>
      </>
    ),
  },
  {
    key: 'total_debit',
    header: 'مجموع حركات مدين (YER)',
    align: 'left',
    nowrap: true,
    headerClassName: 'w-[18%]',
    cellClassName: 'whitespace-nowrap',
    render: (r) => <span className="font-mono font-bold text-xs text-teal-700 dark:text-teal-400 tabular-nums">{fmtYer(r.total_debit_base)}</span>,
  },
  {
    key: 'total_credit',
    header: 'مجموع حركات دائن (YER)',
    align: 'left',
    nowrap: true,
    headerClassName: 'w-[18%]',
    cellClassName: 'whitespace-nowrap',
    render: (r) => <span className="font-mono font-bold text-xs text-[#D64545] tabular-nums">{fmtYer(r.total_credit_base)}</span>,
  },
  {
    key: 'closing_debit',
    header: 'رصيد ختامي مدين (YER)',
    align: 'left',
    nowrap: true,
    headerClassName: 'w-[18%]',
    cellClassName: 'whitespace-nowrap',
    render: (r) => (
      <span className={`font-mono font-bold text-xs tabular-nums ${r.closingDebit > 0 ? 'text-teal-700 dark:text-teal-400' : 'text-[#9E9AA4]'}`}>
        {fmtYer(r.closingDebit)}
      </span>
    ),
  },
  {
    key: 'closing_credit',
    header: 'رصيد ختامي دائن (YER)',
    align: 'left',
    nowrap: true,
    headerClassName: 'w-[18%]',
    cellClassName: 'whitespace-nowrap',
    render: (r) => (
      <span className={`font-mono font-bold text-xs tabular-nums ${r.closingCredit > 0 ? 'text-[#D64545]' : 'text-[#9E9AA4]'}`}>
        {fmtYer(r.closingCredit)}
      </span>
    ),
  },
];

export function JournalTrialBalanceTab({ trialBalance, isTrialLoading }) {
  const tb = trialBalance || { rows: [], grand_total_debit: 0, grand_total_credit: 0, is_balanced: true, diff: 0 };

  const processedRows = React.useMemo(() => {
    return (tb.rows || []).map(r => {
      const isCredit = String(r.nature || '').toLowerCase() === 'credit' ||
        ['خصوم', 'حقوق', 'إيراد', 'liab', 'equity', 'rev', 'شريك', 'شركاء', 'رأس المال'].some(k => String(r.type || '').toLowerCase().includes(k) || String(r.name || '').toLowerCase().includes(k)) ||
        (r.code && (String(r.code).startsWith('2') || String(r.code).startsWith('3') || String(r.code).startsWith('4')));

      let closingDebit = 0;
      let closingCredit = 0;
      const debBal = Number(r.debit_balance_base) || 0;
      const crdBal = Number(r.credit_balance_base) || 0;

      if (debBal > 0.0001) {
        closingDebit = debBal;
      } else if (crdBal > 0.0001) {
        closingCredit = crdBal;
      } else {
        const openDeb = (!isCredit && Number(r.opening_balance_base) > 0) ? Number(r.opening_balance_base) : 0;
        const openCrd = (isCredit && Number(r.opening_balance_base) > 0) ? Number(r.opening_balance_base) : 0;
        const totDeb = openDeb + (Number(r.total_debit_base) || 0);
        const totCrd = openCrd + (Number(r.total_credit_base) || 0);
        const net = totDeb - totCrd;

        if (net > 0.0001) closingDebit = net;
        else if (net < -0.0001) closingCredit = Math.abs(net);
        else if (r.net_balance_base) {
          const absNet = Math.abs(Number(r.net_balance_base));
          if (isCredit) closingCredit = absNet;
          else closingDebit = absNet;
        } else if (isCredit && (totCrd > 0 || Number(r.opening_balance_base) > 0)) {
          closingCredit = Math.abs(totCrd - totDeb) || Number(r.opening_balance_base) || 0;
        }
      }

      if (isCredit) {
        if (closingCredit === 0 && closingDebit > 0) closingCredit = closingDebit;
        closingDebit = 0;
      } else {
        if (closingDebit === 0 && closingCredit > 0) closingDebit = closingCredit;
        closingCredit = 0;
      }

      return { ...r, isCredit, closingDebit, closingCredit };
    });
  }, [tb.rows]);

  const grandDebitMovements = tb.grand_total_debit || processedRows.reduce((s, r) => s + (Number(r.total_debit_base) || 0), 0);
  const grandCreditMovements = tb.grand_total_credit || processedRows.reduce((s, r) => s + (Number(r.total_credit_base) || 0), 0);
  const calcClosingDebit = processedRows.reduce((s, r) => s + (r.closingDebit || 0), 0);
  const calcClosingCredit = processedRows.reduce((s, r) => s + (r.closingCredit || 0), 0);
  const grandClosingDebit = (tb.grand_total_debit_balance && tb.grand_total_debit_balance > 0) ? tb.grand_total_debit_balance : calcClosingDebit;
  const grandClosingCredit = (tb.grand_total_credit_balance && tb.grand_total_credit_balance > 0) ? tb.grand_total_credit_balance : calcClosingCredit;
  const balanceDiff = Math.abs(grandClosingDebit - grandClosingCredit);
  const isBalanced = balanceDiff < 0.05 && Math.abs(grandDebitMovements - grandCreditMovements) < 0.05;

  const footerRow = (
    <tr className="bg-slate-50 dark:bg-[#0F172A] border-t-2 border-slate-200 dark:border-slate-800 font-extrabold text-slate-900 dark:text-white">
      <td className="px-4 py-3.5 text-right align-middle whitespace-nowrap">
        <div className="font-bold text-sm text-slate-900 dark:text-white">الإجمالي العام وتأكيد التوازن</div>
        <div className="mt-1">
          <span className={`inline-flex items-center gap-1 px-3 py-0.5 rounded-full text-xs font-bold ${isBalanced ? 'bg-emerald-100 text-[#137333]' : 'bg-rose-100 text-[#D64545]'}`}>
            {isBalanced ? 'الميزان متوازن ✅' : `⚠️ غير متوازن (فرق: ${balanceDiff.toLocaleString('en-US', { minimumFractionDigits: 2 })})`}
          </span>
        </div>
      </td>
      <td className="px-4 py-3.5 text-left align-middle whitespace-nowrap"><span className="font-mono font-bold text-xs sm:text-sm text-teal-700 dark:text-teal-400 tabular-nums">{fmtYer(grandDebitMovements)}</span></td>
      <td className="px-4 py-3.5 text-left align-middle whitespace-nowrap"><span className="font-mono font-bold text-xs sm:text-sm text-[#D64545] tabular-nums">{fmtYer(grandCreditMovements)}</span></td>
      <td className="px-4 py-3.5 text-left align-middle whitespace-nowrap"><span className="font-mono font-bold text-xs sm:text-sm text-teal-700 dark:text-teal-400 tabular-nums">{fmtYer(grandClosingDebit)}</span></td>
      <td className="px-4 py-3.5 text-left align-middle whitespace-nowrap"><span className="font-mono font-bold text-xs sm:text-sm text-[#D64545] tabular-nums">{fmtYer(grandClosingCredit)}</span></td>
    </tr>
  );

  return (
    <div className="space-y-2.5 pb-6">
      <div className="lp-crm-portal-card bg-white dark:bg-[#111C38] rounded-[24px] border border-slate-200 dark:border-slate-800 shadow-xs p-4 space-y-3">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pb-3 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <span className="text-xl">⚖️</span>
            <div>
              <h3 className="font-bold text-sm text-slate-900 dark:text-white">جدول هيكلة ميزان المراجعة (Trial Balance Layout)</h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">تقرير ميزان المراجعة بالمجاميع والأرصدة بالريال اليمني (YER)</p>
            </div>
          </div>
          <button onClick={() => window.print()} className="px-4 py-2 lp-brand-cta no-lift rounded-full text-white rounded-xl text-xs font-bold flex items-center gap-1.5 shadow-xs cursor-pointer">
            🖨️ <span>طباعة ميزان المراجعة</span>
          </button>
        </div>

        {isTrialLoading ? (
          <div className="text-center py-12 text-fuchsia-700 dark:text-pink-300 text-xs font-bold flex items-center justify-center gap-2">
            <span className="animate-spin text-base">⏳</span>
            <span>جاري احتساب مجاميع وأرصدة ميزان المراجعة من السيرفر وقاعدة البيانات...</span>
          </div>
        ) : (
          <DataTable
            variant="comfortable"
            columns={COLUMNS}
            rows={processedRows}
            rowKey="code"
            emptyMode="block"
            emptyMessage="لا توجد حركات مسجلة في ميزان المراجعة للفترة المحددة ⚖️"
            wrapperClassName="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800"
            tableClassName="table-fixed border-collapse min-w-[850px]"
            theadClassName="bg-slate-50 dark:bg-[#0F172A] text-slate-500 dark:text-slate-400 font-bold border-b border-slate-200 dark:border-slate-800"
            theadRowClassName=""
            thClassName="px-4 py-3 align-middle"
            tbodyClassName="divide-y divide-slate-100 bg-white dark:bg-[#111C38]"
            rowClassName="hover:bg-slate-50 dark:bg-[#0F172A] transition-colors border-b border-slate-200 dark:border-slate-800/60"
            tdClassName="px-4 py-3 align-middle"
            footer={footerRow}
          />
        )}
      </div>
    </div>
  );
}

export default JournalTrialBalanceTab;
