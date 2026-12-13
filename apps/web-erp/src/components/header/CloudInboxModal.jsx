// CloudInboxModal.jsx  Cloud-to-Local Safe Inbox Review & Sync Control Modal
import React, { useState, useEffect, useCallback } from 'react';
import AppModal from '../ui/AppModal.jsx';
import { syncAPI } from '../../services/api/syncApi.js';

const TYPE_LABELS = {
  draft_order: 'مسودة طلب',
  studio_measurement: 'جلسة مقاسات',
  customer_lead: 'عميل جديد',
};

const STATUS_META = {
  PENDING_PULL: { label: 'بانتظار السحب', cls: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800' },
  PULLED: { label: 'للمراجعة', cls: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-800' },
  APPROVED: { label: 'معتمد محلياً', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800' },
  REJECTED: { label: 'مرفوض', cls: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800' },
};

const FILTERS = [
  { id: 'ALL', label: 'الكل' },
  { id: 'PULLED', label: 'للمراجعة' },
  { id: 'PENDING_PULL', label: 'بانتظار السحب' },
  { id: 'APPROVED', label: 'المعتمد' },
  { id: 'REJECTED', label: 'المرفوض' },
];

function summarizePayload(payload) {
  if (!payload || typeof payload !== 'object') return '';
  const parts = [payload.customer_name, payload.phone, payload.model_name || payload.dress_type, payload.total_yer ? `${payload.total_yer} YER` : null].filter(Boolean);
  if (parts.length > 0) return parts.join('  ');
  return Object.keys(payload).slice(0, 3).map((k) => `${k}: ${String(payload[k])}`).join('  ') || '';
}

export function CloudInboxModal({ isOpen, onClose, syncState }) {
  const { isAdmin, isOnline, isSyncing, statusData, pendingTotal, deadLetterTotal, inboxPendingTotal, lastActionMsg, refresh, syncNow, retryFailed } = syncState;
  const [filterStatus, setFilterStatus] = useState('ALL');
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [feedback, setFeedback] = useState('');

  const loadInbox = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await syncAPI.getInbox({ status: filterStatus, limit: 50 }));
    } catch (err) {
      setFeedback(err.message || 'تعذر تحميل صندوق الوارد السحابي');
    } finally {
      setLoading(false);
    }
  }, [filterStatus]);

  useEffect(() => {
    if (!isOpen) return;
    setFeedback('');
    loadInbox();
  }, [isOpen, loadInbox]);

  const handleSyncNow = async () => {
    setFeedback('');
    await syncNow();
    await loadInbox();
  };

  const handleReview = async (item, action) => {
    if (!isAdmin || busyId) return;
    setBusyId(item.id);
    setFeedback('');
    try {
      const res = action === 'approve'
        ? await syncAPI.approveInboxItem(item.id, { review_note: 'اعتماد محلي من لوحة المزامنة' })
        : await syncAPI.rejectInboxItem(item.id, { review_note: 'مرفوض من المراجعة المحلية' });
      const refTxt = res?.local_entity_id ? ` (${res.local_entity_id})` : '';
      setFeedback(action === 'approve' ? `تم اعتماد السجل ${item.cloud_ref_id}${refTxt}` : `تم رفض السجل ${item.cloud_ref_id}`);
      await Promise.all([refresh(), loadInbox()]);
    } catch (err) {
      setFeedback(err.message || 'تعذر تنفيذ الإجراء');
    } finally {
      setBusyId(null);
    }
  };

  const statCards = [
    { label: 'حالة الاتصال', val: isOnline ? 'متصل بالسحابة' : 'وضع أوفلاين', cls: isOnline ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400', dot: isOnline ? 'bg-emerald-500' : 'bg-rose-500' },
    { label: 'صادر معلق (Outbox)', val: pendingTotal, cls: 'font-mono text-slate-900 dark:text-white' },
    { label: 'وارد سحابي (Inbox)', val: inboxPendingTotal, cls: 'font-mono text-sky-600 dark:text-sky-400' },
    { label: 'متعثر (Dead Letter)', val: deadLetterTotal, cls: `font-mono ${deadLetterTotal > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-slate-600 dark:text-slate-300'}` },
  ];

  return (
    <AppModal
      isOpen={isOpen}
      onClose={onClose}
      variant="ws"
      size="3xl"
      portal
      closeIcon=""
      title="مركز المزامنة وصندوق الوارد السحابي"
      subtitle={`العقدة: ${statusData?.node_id || 'LOCAL-NODE-01'}  الوضع: ${statusData?.node_role || 'local'}`}
    >
      <div className="p-4 space-y-3 max-h-[75vh] overflow-y-auto custom-scrollbar text-right" dir="rtl">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          {statCards.map((c) => (
            <div key={c.label} className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/60">
              <div className="text-[10.5px] text-slate-500 dark:text-slate-400">{c.label}</div>
              <div className={`text-xs font-extrabold mt-0.5 flex items-center gap-1.5 ${c.cls}`}>
                {c.dot && <span className={`w-2 h-2 rounded-full ${c.dot}`} />}
                <span>{c.val}</span>
              </div>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1 flex-wrap">
            {FILTERS.map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setFilterStatus(f.id)}
                className={`h-7 px-2.5 rounded-full text-[11px] font-bold border transition cursor-pointer ${
                  filterStatus === f.id
                    ? 'bg-rose-50 text-rose-700 border-rose-300 dark:bg-pink-950/60 dark:text-pink-200 dark:border-pink-700'
                    : 'bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>

          {isAdmin && (
            <div className="flex items-center gap-1.5">
              {deadLetterTotal > 0 && (
                <button type="button" onClick={retryFailed} disabled={isSyncing} className="h-7 px-2.5 rounded-lg text-[11px] font-bold bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800 cursor-pointer disabled:opacity-50">
                  إعادة المتعثر
                </button>
              )}
              <button type="button" onClick={handleSyncNow} disabled={isSyncing} data-testid="modal-sync-now-btn" className="lp-brand-cta h-7 px-3 rounded-lg text-[11px] font-bold cursor-pointer disabled:opacity-50">
                {isSyncing ? 'جاري المزامنة...' : 'مزامنة وسحب الآن'}
              </button>
            </div>
          )}
        </div>

        {(feedback || lastActionMsg) && (
          <div className="px-3 py-1.5 rounded-xl text-[11.5px] font-semibold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200">
            {feedback || lastActionMsg}
          </div>
        )}

        <div className="space-y-2">
          {loading ? (
            <div className="text-center py-8 text-xs text-slate-400 font-bold">جاري تحميل الوارد السحابي...</div>
          ) : items.length === 0 ? (
            <div className="text-center py-8 text-xs text-slate-500 dark:text-slate-400">
              لا توجد سجلات واردة من السحابة ضمن هذا التصنيف حالياً.
            </div>
          ) : items.map((item) => {
            const st = STATUS_META[item.status] || { label: item.status, cls: 'bg-slate-100 text-slate-700 border-slate-200' };
            const canAct = isAdmin && (item.status === 'PENDING_PULL' || item.status === 'PULLED');
            return (
              <div key={item.id} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div className="min-w-0 space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-[11px] font-extrabold text-fuchsia-700 dark:text-pink-300">{item.cloud_ref_id}</span>
                    <span className="text-[10.5px] font-bold px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200">
                      {TYPE_LABELS[item.record_type] || item.record_type}
                    </span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${st.cls}`}>{st.label}</span>
                    {item.local_entity_id && <span className="font-mono text-[10px] text-emerald-700 dark:text-emerald-300"> {item.local_entity_id}</span>}
                  </div>
                  <div className="text-[11.5px] text-slate-600 dark:text-slate-300 truncate">{summarizePayload(item.payload_json)}</div>
                </div>
                {canAct && (
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button type="button" disabled={busyId === item.id} onClick={() => handleReview(item, 'approve')} className="h-7 px-2.5 rounded-lg text-[11px] font-bold bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer disabled:opacity-50">
                      اعتماد
                    </button>
                    <button type="button" disabled={busyId === item.id} onClick={() => handleReview(item, 'reject')} className="h-7 px-2.5 rounded-lg text-[11px] font-bold bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800 cursor-pointer disabled:opacity-50">
                      رفض
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </AppModal>
  );
}

export default CloudInboxModal;