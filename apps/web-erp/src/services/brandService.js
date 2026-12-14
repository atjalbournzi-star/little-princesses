import { apiFetch } from './api/apiClient.js';
// brandService.js — Dynamic White-Label Branding Engine (ES Module)

const STORAGE_KEY_PROFILE = 'erp_company_profile_v1';
export const EVENT_BRAND_CHANGED = 'erp:brandProfileChanged';

export const DEFAULT_PROFILE = {
  name: 'نظام الإدارة المتكامل',
  shortName: 'ERP Master',
  tradeName: 'نظام الإدارة المتكامل',
  tagline: 'نظام تخطيط موارد المؤسسات الموحد',
  phone: '',
  address: '',
  email: '',
  taxNumber: '',
  commercialRegister: '',
  vatEnabled: false,
  defaultVatRate: 0.15,
  logoUrl: '',
  systemIcon: '🪡',
  footerNote: '',
};

function loadCachedDisplayProfile() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_PROFILE);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        return {
          ...DEFAULT_PROFILE,
          name: parsed.name || DEFAULT_PROFILE.name,
          shortName: parsed.shortName || DEFAULT_PROFILE.shortName,
          tagline: parsed.tagline || DEFAULT_PROFILE.tagline,
          phone: parsed.phone || '',
          address: parsed.address || '',
          email: parsed.email || '',
          taxNumber: parsed.taxNumber || '',
          commercialRegister: parsed.commercialRegister || '',
          vatEnabled: Boolean(parsed.vatEnabled),
          defaultVatRate: Number(parsed.defaultVatRate ?? 0.15),
          logoUrl: parsed.logoUrl || '',
          systemIcon: parsed.systemIcon && parsed.systemIcon !== '🏢' ? parsed.systemIcon : '🪡',
        };
      }
    }
  } catch (e) {}
  return { ...DEFAULT_PROFILE };
}

function cacheDisplayProfile(profile) {
  try {
    localStorage.setItem(STORAGE_KEY_PROFILE, JSON.stringify({
      name: profile.name || DEFAULT_PROFILE.name,
      shortName: profile.shortName || DEFAULT_PROFILE.shortName,
      tagline: profile.tagline || DEFAULT_PROFILE.tagline,
      phone: profile.phone || '',
      address: profile.address || '',
      email: profile.email || '',
      taxNumber: profile.taxNumber || '',
      commercialRegister: profile.commercialRegister || '',
      vatEnabled: Boolean(profile.vatEnabled),
      defaultVatRate: Number(profile.defaultVatRate ?? 0.15),
      logoUrl: profile.logoUrl || '',
      systemIcon: profile.systemIcon && profile.systemIcon !== '🏢' ? profile.systemIcon : '🪡',
    }));
  } catch (e) {}
}

function updateDocumentTitle(profile) {
  if (typeof document !== 'undefined' && profile) {
    const titleName = profile.name && profile.name.trim() ? profile.name.trim() : DEFAULT_PROFILE.name;
    document.title = `${titleName} | ERP Master`;
  }
}

let currentProfile = loadCachedDisplayProfile();
updateDocumentTitle(currentProfile);

export function cleanText(text, fallback) {
  if (!text || typeof text !== 'string') return fallback || '';
  return text.trim() || fallback || '';
}

export function getProfile() {
  return { ...currentProfile };
}

export function saveProfile(newProfile) {
  try {
    currentProfile = { ...currentProfile, ...newProfile };
    cacheDisplayProfile(currentProfile);
    updateDocumentTitle(currentProfile);
    const token = typeof localStorage !== 'undefined' ? localStorage.getItem('erp_auth_token') : null;
    if (typeof fetch === 'function' && token) {
      apiFetch('/api/system/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          company_name: currentProfile.name || currentProfile.company_name || '',
          phone: currentProfile.phone || '',
          address: currentProfile.address || '',
          email: currentProfile.email || '',
          tax_number: currentProfile.taxNumber || currentProfile.tax_number || '',
          commercial_register: currentProfile.commercialRegister || currentProfile.commercial_register || '',
          vat_enabled: Boolean(currentProfile.vatEnabled ?? currentProfile.vat_enabled ?? false),
          default_vat_rate: Number(currentProfile.defaultVatRate ?? currentProfile.default_vat_rate ?? 0.15),
          logo_url: currentProfile.logoUrl || currentProfile.logo_url || '',
        }),
      }).catch((err) => console.warn('BrandService saveProfile sync note:', err));
    }
    window.dispatchEvent(new CustomEvent(EVENT_BRAND_CHANGED, { detail: currentProfile }));
    return { success: true, profile: currentProfile };
  } catch (e) {
    return { success: false, error: e.message };
  }
}

export async function syncFromBackend() {
  try {
    const token = typeof localStorage !== 'undefined' ? localStorage.getItem('erp_auth_token') : null;
    if (!token) return;
    const res = await apiFetch('/api/settings', { silent: true, headers: { Authorization: `Bearer ${token}` } });
    if (res.ok) {
      const d = await res.json();
      const comp = d.company || d.company_profile;
      if (comp && (comp.company_name || comp.name)) {
        const name = comp.company_name || comp.name || DEFAULT_PROFILE.name;
        currentProfile = {
          name,
          shortName: comp.shortName || (name ? name.split('|')[0].trim() : DEFAULT_PROFILE.shortName),
          tradeName: comp.tradeName || name,
          tagline: comp.tagline || DEFAULT_PROFILE.tagline,
          phone: comp.phone || '',
          address: comp.address || '',
          email: comp.email || '',
          taxNumber: comp.tax_number || comp.tax_id || comp.taxNumber || '',
          commercialRegister: comp.commercial_register || comp.cr_number || comp.commercialRegister || '',
          vatEnabled: Boolean(comp.vat_enabled ?? comp.vatEnabled ?? false),
          defaultVatRate: Number(comp.default_vat_rate ?? comp.defaultVatRate ?? 0.15),
          logoUrl: comp.logo_url || comp.logoUrl || '',
          systemIcon: comp.systemIcon && comp.systemIcon !== '🏢' ? comp.systemIcon : '🪡',
          footerNote: comp.footerNote || '',
        };
        cacheDisplayProfile(currentProfile);
        updateDocumentTitle(currentProfile);
        window.dispatchEvent(new CustomEvent(EVENT_BRAND_CHANGED, { detail: currentProfile }));
      }
    }
  } catch (e) {}
}

export const BrandService = { getProfile, saveProfile, cleanText, syncFromBackend, DEFAULT_PROFILE, EVENT_BRAND_CHANGED };
export default BrandService;
