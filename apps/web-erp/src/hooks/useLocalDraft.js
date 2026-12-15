// useLocalDraft.js  Safe Local Draft Recovery + PostgreSQL VARCHAR maxLength SSOT
import { useEffect, useRef, useCallback } from 'react';
import { getActiveTenantId } from '../services/api/apiCore.js';

export const DB_FIELD_MAX_LENGTHS = Object.freeze({
  name: 150,
  child_name: 100,
  phone: 30,
  city: 100,
  supplier_city: 50,
  invoice_no: 50,
  entry_no: 50,
  unit: 20,
  reference_no: 100,
  sku: 100,
  model_name: 255,
  color: 100,
  notes: 2000,
});

const DRAFT_TTL_MS = 24 * 60 * 60 * 1000;

function buildDraftKey(formKey) {
  const tid = (typeof getActiveTenantId === 'function' ? getActiveTenantId() : 'default') || 'default';
  return `lp_draft:${tid}:${formKey}`;
}

export function readLocalDraft(formKey) {
  try {
    const raw = localStorage.getItem(buildDraftKey(formKey));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || !parsed.savedAt) return null;
    if (Date.now() - Number(parsed.savedAt) > DRAFT_TTL_MS) {
      localStorage.removeItem(buildDraftKey(formKey));
      return null;
    }
    return parsed.data ?? null;
  } catch {
    return null;
  }
}

export function clearLocalDraft(formKey) {
  try {
    localStorage.removeItem(buildDraftKey(formKey));
  } catch {
    // ignore storage quota/privacy restrictions
  }
}

export function useLocalDraft(formKey, stateSnapshot, { enabled = true, isDirty = true, debounceMs = 450 } = {}) {
  const timerRef = useRef(null);

  useEffect(() => {
    if (!enabled || !formKey || !isDirty) return undefined;
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => {
      try {
        localStorage.setItem(buildDraftKey(formKey), JSON.stringify({ savedAt: Date.now(), data: stateSnapshot }));
      } catch {
        // ignore quota errors
      }
    }, debounceMs);
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [formKey, enabled, isDirty, debounceMs, stateSnapshot]);

  const clearDraft = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    clearLocalDraft(formKey);
  }, [formKey]);

  const loadDraft = useCallback(() => readLocalDraft(formKey), [formKey]);
  return { loadDraft, clearDraft };
}
