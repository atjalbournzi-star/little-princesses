// SyncStatusBadge.jsx  Compact Topbar Connectivity, Outbox/Inbox Counter & Admin Sync Trigger
import React, { useState } from 'react';
import { useSyncStatus } from './useSyncStatus.js';
import { CloudInboxModal } from './CloudInboxModal.jsx';

export function SyncStatusBadge({ currentUser, variant = 'suite' }) {
  const syncState = useSyncStatus(currentUser);
  const {
    isAdmin, canViewInbox, isOnline, isSyncing,
    pendingTotal, deadLetterTotal, inboxPendingTotal, localDraftsCount = 0,
    refresh, syncNow,
  } = syncState;
  const [modalOpen, setModalOpen] = useState(false);

  const isSidebar = variant === 'sidebar';
  const isRadial = variant === 'radial';
  const btnCls = isSidebar
    ? 'lp-topbar-btn h-[26px] px-2 rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] text-white dark:text-slate-200 text-[10.5px] font-bold flex items-center gap-1.5 cursor-pointer transition shrink-0'
    : isRadial
      ? 'lp-radial-pill-btn no-lift h-8 px-2.5 rounded-xl text-xs font-bold flex items-center gap-1.5 cursor-pointer shrink-0'
      : 'lp-radial-pill-btn lp-suite-pill no-lift h-7 px-2 rounded-lg text-[10.5px] font-bold flex items-center gap-1.5 cursor-pointer shrink-0';
  const iconBtnCls = isSidebar
    ? 'lp-topbar-btn w-[26px] h-[26px] rounded-md bg-white/15 hover:bg-white/25 dark:bg-slate-900 dark:hover:bg-slate-800 border border-white/25 dark:border-[#263248] text-white dark:text-slate-200 flex items-center justify-center cursor-pointer transition shrink-0'
    : isRadial
      ? 'lp-radial-pill-btn no-lift w-8 h-8 rounded-xl flex items-center justify-center cursor-pointer shrink-0'
      : 'lp-radial-pill-btn lp-suite-pill no-lift w-7 h-7 rounded-lg flex items-center justify-center cursor-pointer shrink-0';

  const dotCls = isSyncing
    ? 'bg-sky-400 animate-ping'
    : !isOnline
      ? 'bg-rose-400'
      : deadLetterTotal > 0
        ? 'bg-amber-400'
        : 'bg-emerald-400';

  const tooltip = isOnline
    ? `متصل  صادر معلق: ${pendingTotal}  وارد: ${inboxPendingTotal}  مسودات محلية: ${localDraftsCount}`
    : `أوفلاين (محلي-أولاً)  صادر محفوظ: ${pendingTotal}  مسودات محلية: ${localDraftsCount}`;

  return (
    <React.Fragment>
      <div className="flex items-center gap-1 shrink-0" data-testid="sync-status-widget">
        <button
          type="button"
          onClick={() => (canViewInbox ? setModalOpen(true) : refresh())}
          data-testid="sync-status-badge"
          className={btnCls}
          title={tooltip}
          aria-label={tooltip}
        >
          <span className={`w-2 h-2 rounded-full shrink-0 ${dotCls}`} />
          <span className="hidden md:inline">{isOnline ? 'متصل' : 'أوفلاين'}</span>
          {pendingTotal > 0 && (
            <span
              data-testid="sync-pending-count"
              className="px-1.5 py-0.2 rounded-full bg-amber-500/90 text-white font-mono text-[9.5px] leading-tight"
              title="عمليات بانتظار الرفع للسحابة"
            >
              {pendingTotal}
            </span>
          )}
          {localDraftsCount > 0 && (
            <span
              data-testid="sync-drafts-count"
              className="px-1.5 py-0.2 rounded-full bg-fuchsia-600/90 text-white font-mono text-[9.5px] leading-tight"
              title="مسودات نماذج محفوظة محلياً"
            >
              {localDraftsCount}
            </span>
          )}
          {inboxPendingTotal > 0 && (
            <span
              data-testid="sync-inbox-count"
              className="px-1.5 py-0.2 rounded-full bg-sky-500/90 text-white font-mono text-[9.5px] leading-tight"
              title="سجلات واردة من السحابة للمراجعة"
            >
              {inboxPendingTotal}
            </span>
          )}
        </button>

        {isAdmin && (
          <button
            type="button"
            onClick={syncNow}
            disabled={isSyncing}
            data-testid="topbar-sync-now-btn"
            className={iconBtnCls}
            title="مزامنة الآن (رفع الصادر وسحب الوارد السحابي)"
            aria-label="مزامنة الآن"
          >
            <svg
              className={`w-3.5 h-3.5 ${isSyncing ? 'animate-spin' : ''}`}
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.1"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
              <path d="M3 3v5h5" />
              <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16" />
              <path d="M16 16h5v5" />
            </svg>
          </button>
        )}
      </div>

      {canViewInbox && (
        <CloudInboxModal isOpen={modalOpen} onClose={() => setModalOpen(false)} syncState={syncState} />
      )}
    </React.Fragment>
  );
}

export default SyncStatusBadge;