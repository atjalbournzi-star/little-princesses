// src/features/customers/hooks/useCustomerPortalMeta.js
// Dynamic reference metadata loader from PostgreSQL for the Central Customer Portal (Zero Hardcode)
import { apiFetch } from '../../../services/api/apiClient.js';
import { useState, useEffect } from 'react';

const EMPTY_META = {
  currencies: [],
  accounts: [],
  segments: [],
  size_matrices: [],
  categories: [],
  platforms: [],
  payment_methods: [],
  delivery_modes: [],
  comfort_options: [],
  inventory_summary: [],
};

let _cachedMeta = null;

export function useCustomerPortalMeta() {
  const [meta, setMeta] = useState(() => _cachedMeta || EMPTY_META);
  const [loading, setLoading] = useState(!_cachedMeta);

  useEffect(() => {
    let active = true;
    const load = () => {
      apiFetch('/api/crm/customers/metadata')
        .then((r) => r.json())
        .then((res) => {
          if (!active) return;
          const d = res?.data || res;
          if (d && typeof d === 'object' && !Array.isArray(d)) {
            const next = { ...EMPTY_META, ...d };
            _cachedMeta = next;
            setMeta(next);
          }
        })
        .catch(() => {})
        .finally(() => { if (active) setLoading(false); });
    };
    load();
    const onRefresh = () => load();
    window.addEventListener('erp:financialsChanged', onRefresh);
    window.addEventListener('erp:customersChanged', onRefresh);
    return () => {
      active = false;
      window.removeEventListener('erp:financialsChanged', onRefresh);
      window.removeEventListener('erp:customersChanged', onRefresh);
    };
  }, []);

  return { portalMeta: meta, metaLoading: loading };
}

if (typeof window !== 'undefined') {
  window.useCustomerPortalMeta = useCustomerPortalMeta;
}

export default useCustomerPortalMeta;
