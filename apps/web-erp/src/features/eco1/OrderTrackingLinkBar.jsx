import React, { useState } from 'react';
import { resolveRoleFlags } from '../../config/rbac.js';
import { getActiveStoredUser, issueOrderTrackingToken, revokeOrderTrackingTokens } from '../../services/api/eco1Api.js';

export function OrderTrackingLinkBar({ order, currentUser, showToast }) {
  const user = getActiveStoredUser(currentUser);
  const { isAdmin, isAccountant } = resolveRoleFlags(user?.role);
  const [busy, setBusy] = useState(false);
  const [trackUrl, setTrackUrl] = useState('');

  if (!order?.id || (!isAdmin && !isAccountant)) return null;

  const handleIssue = async () => {
    setBusy(true);
    try {
      const res = await issueOrderTrackingToken(String(order.id), 30);
      const url = `${window.location.origin}/track/${res.token}`;
      setTrackUrl(url);
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(url).catch(() => {});
      if (showToast) showToast('تم إصدار ونسخ رابط تتبّع العميلة الآمن (SHA-256) بنجاح');
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر إصدار رابط التتبّع', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleRevoke = async () => {
    setBusy(true);
    try {
      const res = await revokeOrderTrackingTokens(String(order.id));
      setTrackUrl('');
      if (showToast) showToast(`تم إلغاء ${res?.revoked_count ?? 0} رابط تتبّع نشط لهذا الطلب`);
    } catch (err) {
      if (showToast) showToast(err.message || 'تعذر إلغاء روابط التتبّع', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="p-3 rounded-2xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800 space-y-2 text-xs" dir="rtl">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-bold text-indigo-900 dark:text-indigo-200">بوابة تتبّع العميلة المباشرة (Zero-Leak Portal)</span>
        <div className="flex items-center gap-1.5">
          <button type="button" disabled={busy} onClick={handleIssue} className="h-7 px-3 rounded-full text-[11px] font-bold bg-indigo-600 hover:bg-indigo-700 text-white cursor-pointer disabled:opacity-50">
            {busy ? 'جاري التنفيذ...' : 'إصدار ونسخ رابط التتبّع'}
          </button>
          <button type="button" disabled={busy} onClick={handleRevoke} className="h-7 px-3 rounded-full text-[11px] font-bold border border-rose-300 dark:border-rose-700 text-rose-700 dark:text-rose-300 bg-white dark:bg-slate-900 cursor-pointer disabled:opacity-50">
            إلغاء الروابط
          </button>
        </div>
      </div>
      {trackUrl && (
        <div className="flex items-center justify-between gap-2 bg-white dark:bg-slate-900 px-2.5 py-1.5 rounded-xl border border-indigo-200 dark:border-indigo-700">
          <a href={trackUrl} target="_blank" rel="noreferrer" dir="ltr" className="font-mono text-[11px] text-indigo-700 dark:text-indigo-300 truncate underline">
            {trackUrl}
          </a>
          <button type="button" onClick={() => navigator.clipboard?.writeText(trackUrl)} className="text-[10.5px] font-bold text-slate-600 dark:text-slate-300 shrink-0 cursor-pointer">
            نسخ
          </button>
        </div>
      )}
    </div>
  );
}

export default OrderTrackingLinkBar;
