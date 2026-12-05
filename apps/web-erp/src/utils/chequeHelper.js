// chequeHelper.js  Cheques & Bank Reconciliation SSOT Helper (@contracts/erp_contracts.json)

import contracts from '@contracts/erp_contracts.json';

const [ST_RECEIVED, ST_DEPOSITED, ST_CLEARED, ST_BOUNCED] = contracts.cheque_statuses;
const [RECON_DRAFT, RECON_RECONCILED] = contracts.bank_recon_statuses;

export const CHEQUE_STATUS = Object.freeze({
  RECEIVED: ST_RECEIVED,
  DEPOSITED: ST_DEPOSITED,
  CLEARED: ST_CLEARED,
  BOUNCED: ST_BOUNCED,
});

export const BANK_RECON_STATUS = Object.freeze({
  DRAFT: RECON_DRAFT,
  RECONCILED: RECON_RECONCILED,
});

export const CHEQUE_STATUS_LIST = Object.freeze([...contracts.cheque_statuses]);

export const CHEQUE_STATUS_META = Object.freeze({
  [ST_RECEIVED]: { label: 'بالخزينة (103.01)', cls: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-500/10 dark:text-sky-300 dark:border-sky-800' },
  [ST_DEPOSITED]: { label: 'برسم التحصيل (103.02)', cls: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/10 dark:text-amber-300 dark:border-amber-800' },
  [ST_CLEARED]: { label: 'محصّل بالبنك', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-800' },
  [ST_BOUNCED]: { label: 'مرتد / مرفوض', cls: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-800' },
});

export default { CHEQUE_STATUS, BANK_RECON_STATUS, CHEQUE_STATUS_LIST, CHEQUE_STATUS_META };
