// mfgBomApi.js  Manufacturing Standard BOM, Scrap/Variance Posting & Yield Report API Client
import { ecoReq, formatEcoNum, getActiveStoredUser } from './eco1Api.js';

export { formatEcoNum as formatMfgNum, getActiveStoredUser };

export const fetchBomItems = (query = {}) =>
  ecoReq('/api/mfg/bom', { query, fallback: 'تعذر جلب معايير قائمة المواد (BOM)' });

export const saveBomItem = (payload) =>
  ecoReq('/api/mfg/bom', { method: 'POST', body: payload, fallback: 'تعذر حفظ معيار قائمة المواد (BOM)' });

export const deleteBomItem = (bomId) =>
  ecoReq(`/api/mfg/bom/${encodeURIComponent(bomId)}`, { method: 'DELETE', fallback: 'تعذر حذف بند قائمة المواد' });

export const postScrapVariance = (payload) =>
  ecoReq('/api/mfg/scrap-variance', { method: 'POST', body: payload, fallback: 'تعذر تسجيل الهالك وترحيل الانحراف' });

export const fetchVarianceReport = (query = {}) =>
  ecoReq('/api/mfg/variance-report', { query, fallback: 'تعذر جلب تقرير الهالك والانحراف' });
