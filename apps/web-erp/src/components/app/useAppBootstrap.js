// useAppBootstrap.js — Auth Session Restore & Global Window Event Listeners

import { useEffect } from 'react';
import { DEFINITIONS as CURRENCY_DEFS } from '../../services/currency/currencyRates.js';
import { BrandService } from '../../services/brandService.js';
import { authAPI } from '../../services/api/authApi.js';
import { LP_OFFLINE_MSG } from '../../services/api/networkResilience.js';

export function useAppBootstrap({
  setCurrentUser,
  setIsAuthenticated,
  setLoginModalOpen,
  setAuthChecked,
  setSystemCurrency,
  setBrandProfile,
  showToast,
}) {
  useEffect(() => {
    let bootTimer = null;
    const token = localStorage.getItem('erp_auth_token');
    if (!token) {
      setIsAuthenticated(false);
      setLoginModalOpen(true);
      setAuthChecked(true);
    } else {
      bootTimer = setTimeout(() => setAuthChecked(true), 26000);
      Promise.resolve(authAPI.getCurrentUser())
        .then((u) => {
          if (u) {
            setCurrentUser(u);
            setIsAuthenticated(true);
            setLoginModalOpen(false);
            BrandService.syncFromBackend().catch(() => {});
          } else {
            setIsAuthenticated(false);
            setLoginModalOpen(true);
          }
        })
        .catch(() => { setIsAuthenticated(false); setLoginModalOpen(true); })
        .finally(() => { if (bootTimer) clearTimeout(bootTimer); setAuthChecked(true); });
    }

    const onUnauth = () => {
      if (bootTimer) clearTimeout(bootTimer);
      setIsAuthenticated(false);
      setCurrentUser(null);
      setLoginModalOpen(true);
      setAuthChecked(true);
    };
    const onNetErr = (e) => showToast(e?.detail?.message || LP_OFFLINE_MSG);
    const onCurr = (e) => {
      const f = CURRENCY_DEFS.find((c) => c.code === e.detail?.code);
      if (f) setSystemCurrency(f);
    };
    const onBrand = (e) => { if (e.detail) setBrandProfile(e.detail); };
    const onInput = (e) => {
      if ((e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') && typeof e.target.value === 'string' && /[٠-٩]/.test(e.target.value)) {
        e.target.value = e.target.value.replace(/[٠-٩]/g, (c) => '0123456789'['٠١٢٣٤٥٦٧٨٩'.indexOf(c)]);
        e.target.dispatchEvent(new Event('input', { bubbles: true }));
      }
    };

    window.addEventListener('erp:unauthorized', onUnauth);
    window.addEventListener('lp:networkError', onNetErr);
    window.addEventListener('erp:currencyChanged', onCurr);
    window.addEventListener('erp:brandProfileChanged', onBrand);
    document.addEventListener('input', onInput, true);
    return () => {
      window.removeEventListener('erp:unauthorized', onUnauth);
      window.removeEventListener('lp:networkError', onNetErr);
      window.removeEventListener('erp:currencyChanged', onCurr);
      window.removeEventListener('erp:brandProfileChanged', onBrand);
      document.removeEventListener('input', onInput, true);
    };
  }, [
    setCurrentUser,
    setIsAuthenticated,
    setLoginModalOpen,
    setAuthChecked,
    setSystemCurrency,
    setBrandProfile,
    showToast,
  ]);
}

export default useAppBootstrap;
