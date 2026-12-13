// api.js — Central API Facade & Unified Network Dispatcher (ES Module, No loadAllData / No callGAS)

import { authAPI, usersAPI, tenantAPI, auditAPI, sequenceAPI } from './api/authApi.js';
import { customerAPI } from './api/customersApi.js';
import { salesAPI, orderAPI, paymentAPI } from './api/ordersApi.js';
import { inventoryAPI } from './api/inventoryApi.js';
import { productionAPI, bomAPI, productAPI, qualityAPI } from './api/atelierApi.js';
import { measurementApi } from './api/measurementApi.js';
import {
  suggestAccountCode, saveAccount, deleteAccount, getAccountAuditLogs,
  journalAPI, expenseAPI, reportsAPI,
} from './api/accountingApi.js';
import { settingsAPI, backupAPI, fetchSyncStatus, syncGoogleSheets, hrAPI } from './api/systemApi.js';
import { jobRolesAPI } from './api/jobRolesApi.js';
import { marketingAPI } from './api/marketingApi.js';
import { fixedAssetsAPI, reverseJournalEntryAPI, closeFiscalYearAPI } from './api/fixedAssetsApi.js';
import { chequesAPI, bankReconAPI } from './api/treasuryOpsApi.js';
import { syncAPI } from './api/syncApi.js';

export const API = {
  auth: authAPI,
  users: usersAPI,
  tenant: tenantAPI,
  audit: auditAPI,
  sequence: sequenceAPI,
  customers: customerAPI,
  sales: salesAPI,
  orders: orderAPI,
  payments: paymentAPI,
  inventory: inventoryAPI,
  production: productionAPI,
  bom: bomAPI,
  products: productAPI,
  quality: qualityAPI,
  measurement: measurementApi,
  accounting: {
    suggestAccountCode,
    saveAccount,
    deleteAccount,
    getAuditLogs: getAccountAuditLogs,
      journal: journalAPI,
    expenses: expenseAPI,
    reports: reportsAPI,
    fixedAssets: fixedAssetsAPI,
    cheques: chequesAPI,
    bankRecon: bankReconAPI,
    reverseJournal: reverseJournalEntryAPI,
    closeFiscalYear: closeFiscalYearAPI,
  },
  system: {
    settings: settingsAPI,
    backup: backupAPI,
    syncStatus: fetchSyncStatus,
    syncSheets: syncGoogleSheets,
  },
  hr: hrAPI,
  jobRoles: jobRolesAPI,
  marketing: marketingAPI,
  sync: syncAPI,
};

export const api = API;
export default API;
