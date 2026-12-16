// useSyncStatus.js  Live Connectivity, Outbox Pending & Cloud Inbox Polling Hook
import { useState, useEffect, useCallback, useRef } from 'react';
import { syncAPI } from '../../services/api/syncApi.js';
import { ROLES, normalizeRole } from '../../config/rbac.js';
import { countActiveLocalDrafts } from '../../hooks/useLocalDraft.js';

const POLL_MS = 45000;

export function useSyncStatus(currentUser) {
  const role = normalizeRole(currentUser?.role);
  const isAdmin = role === ROLES.ADMIN || role === ROLES.PLATFORM_SUPER_ADMIN || role === 'super_admin';
  const canViewInbox = isAdmin || role === 'accountant';

  const [browserOnline, setBrowserOnline] = useState(() =>
    typeof navigator === 'undefined' ? true : navigator.onLine !== false
  );
  const [statusData, setStatusData] = useState(null);
  const [serverReachable, setServerReachable] = useState(true);
  const [isSyncing, setIsSyncing] = useState(false);
  const [lastActionMsg, setLastActionMsg] = useState('');
  const [localDraftsCount, setLocalDraftsCount] = useState(() => countActiveLocalDrafts());

  useEffect(() => {
    const syncDrafts = () => setLocalDraftsCount(countActiveLocalDrafts());
    window.addEventListener('erp:draftsChanged', syncDrafts);
    window.addEventListener('storage', syncDrafts);
    return () => { window.removeEventListener('erp:draftsChanged', syncDrafts); window.removeEventListener('storage', syncDrafts); };
  }, []);
  const mountedRef = useRef(true);
  const failStreakRef = useRef(0);

  const refresh = useCallback(async () => {
    try {
      const data = await syncAPI.getStatus();
      if (!mountedRef.current) return null;
      failStreakRef.current = 0;
      setStatusData(data);
      setServerReachable(true);
      return data;
    } catch (err) {
      if (!mountedRef.current) return null;
      if (!navigator.onLine) {
        setServerReachable(false);
      } else if (err?.isNetworkError || err?.isTimeout) {
        failStreakRef.current += 1;
        if (failStreakRef.current >= 2) setServerReachable(false);
      }
      return null;
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    refresh();
    const onOnline = () => { setBrowserOnline(true); refresh(); };
    const onOffline = () => { setBrowserOnline(false); setServerReachable(false); };
    const timer = setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      refresh();
    }, POLL_MS);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      mountedRef.current = false;
      clearInterval(timer);
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [refresh]);

  const syncNow = useCallback(async () => {
    if (!isAdmin || isSyncing) return null;
    setIsSyncing(true);
    setLastActionMsg('');
    try {
      const [pushRes, pullRes] = await Promise.all([
        syncAPI.triggerSync(25).catch((e) => ({ online: false, error: e.message })),
        syncAPI.pullInbox(25).catch((e) => ({ online: false, error: e.message })),
      ]);
      const fresh = await refresh();
      if (mountedRef.current) {
        const pushed = Number(pushRes?.synced || 0);
        const pulled = Number(pullRes?.pulled || 0);
        setLastActionMsg(`تمت المزامنة (رفع: ${pushed} | سحب وارد: ${pulled})`);
      }
      return { pushRes, pullRes, status: fresh };
    } finally {
      if (mountedRef.current) setIsSyncing(false);
    }
  }, [isAdmin, isSyncing, refresh]);

  const retryFailed = useCallback(async () => {
    if (!isAdmin || isSyncing) return null;
    setIsSyncing(true);
    try {
      const res = await syncAPI.retryFailed();
      await refresh();
      if (mountedRef.current) setLastActionMsg(`تمت إعادة جدولة ${res?.requeued || 0} عملية`);
      return res;
    } finally {
      if (mountedRef.current) setIsSyncing(false);
    }
  }, [isAdmin, isSyncing, refresh]);

  const nodeOnline = statusData?.node_state ? statusData.node_state.is_online !== false : true;
  const isOnline = browserOnline && serverReachable && nodeOnline;
  const pendingTotal = Number(statusData?.pending_total || 0);
  const deadLetterTotal = Number(statusData?.dead_letter_total || 0);
  const inboxPendingTotal = Number(statusData?.inbox_pending_total || 0);
  const inboxReadyCount = Number(statusData?.inbox_ready_for_review || 0);

  return {
    isAdmin,
    canViewInbox,
    isOnline,
    isSyncing,
    statusData,
    pendingTotal,
    deadLetterTotal,
    inboxPendingTotal,
    inboxReadyCount,
    localDraftsCount,
    lastActionMsg,
    refresh,
    syncNow,
    retryFailed,
  };
}

export default useSyncStatus;