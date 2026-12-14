// useWatchdogAlerts.js — Atelier Watchdog Radar Polling Hook for Contextual Topbar

import { apiFetch } from '../../services/api/apiClient.js';
import { useState, useEffect } from 'react';

export function useWatchdogAlerts(enabled = true) {
  const [watchdogData, setWatchdogData] = useState(null);

  useEffect(() => {
    if (!enabled) return undefined;
    let isMounted = true;

    const fetchWatchdog = async () => {
      if (typeof document !== 'undefined' && document.hidden) return;
      try {
        const res = await apiFetch('/api/atelier/watchdog', { silent: true, timeoutMs: 35000 });
        if (res.ok) {
          const data = await res.json();
          if (data && data.success && isMounted) {
            setWatchdogData(data.data);
            window.dispatchEvent(new CustomEvent('lp:watchdogData', { detail: data.data }));
          }
        }
      } catch (e) {}
    };

    fetchWatchdog();
    const timer = setInterval(fetchWatchdog, 120000);
    return () => {
      isMounted = false;
      clearInterval(timer);
    };
  }, [enabled]);

  const totalAlerts =
    (watchdogData?.urgent_count || 0) +
    (watchdogData?.fittings_today_count || 0) +
    (watchdogData?.alterations_pending_count || 0);

  return { watchdogData, totalAlerts };
}

export default useWatchdogAlerts;
