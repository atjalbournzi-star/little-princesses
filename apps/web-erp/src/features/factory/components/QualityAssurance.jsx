import { apiFetch } from '../../../services/api/apiClient.js';
import React from 'react';
import { QualityAssurance } from '../../QualityAssurance.jsx';
import { FactoryService } from '../services/factoryService.js';
import { formatApiError } from '../../../services/api/apiCore.js';

// src/features/factory/components/QualityAssurance.jsx
// محطة الفحص الفني لفساتين الأزياء الراقية (Garment Quality Inspection Station)
const QC_ITEMS = [
  { id: 'measurements', title: 'مطابقة المقاسات', desc: 'مطابقة محيط الصدر، الخصر، وطول الفستان مع جدول مقاسات الأميرة.' },
  { id: 'stitching', title: 'سلامة الدرزات والسحاب', desc: 'نظافة السرفلة الداخلية، استقامة الخياطة، وسلاسة السحاب المخفي.' },
  { id: 'embellishment', title: 'ثبات الشك والتطريز', desc: 'التأكد من ثبات الخرز والتطريز وعدم وجود خيوط متدلية.' },
  { id: 'finishing', title: 'النظافة والكي النهائي', desc: 'خلو الفستان من البقع، كواش قماش الستان والتول بشكل فاخر.' }
];
export function GarmentQualityModal(props) {
  const { onClose, setIsModalOpen, qcModalData, setQcModalData, orders = [], setOrders, setFactory, reloadOrders, fetchOrders, refreshOrders, onRefresh, showToast } = props;
  const [isVisible, setIsVisible] = React.useState(true);
  const data = qcModalData || props.order || null;
  const isExplicit = props.isOpen === true;

const [selectedOrderCode, setSelectedOrderCode] = React.useState('');
  const [dressModel, setDressModel] = React.useState('');
  const [tailorName, setTailorName] = React.useState('');
  const [checklist, setChecklist] = React.useState({ measurements: 'pass', stitching: 'pass', embellishment: 'pass', finishing: 'pass' });
  const [reworkActive, setReworkActive] = React.useState(false);
  const [defectReason, setDefectReason] = React.useState('');
  const [reworkAction, setReworkAction] = React.useState('');
  const [submittingQc, setSubmittingQc] = React.useState(false);

  React.useEffect(() => {
    if (qcModalData || props.order) {
      setIsVisible(true);
      const cur = qcModalData || props.order;
      if (cur.order_no || cur.id) setSelectedOrderCode(cur.order_no || cur.id);
      if (cur.product || cur.product_name) setDressModel(cur.product || cur.product_name);
      if (cur.tailor || cur.tailor_name) setTailorName(cur.tailor || cur.tailor_name);
    }
  }, [qcModalData, props.order]);

  const notify = (msg, type = 'info') => {
    if (typeof showToast === 'function') showToast(msg, type);
    else if (typeof window.showToast === 'function') window.showToast(msg, type);
  };

  const closeHandler = (e) => {
    if (e && typeof e.stopPropagation === 'function') e.stopPropagation();
    setIsVisible(false);
    if (typeof setQcModalData === 'function') setQcModalData(null);
    if (typeof setIsModalOpen === 'function') setIsModalOpen(false);
    if (typeof onClose === 'function') onClose();
    if (typeof props.onCancel === 'function') props.onCancel();
  };

  React.useEffect(() => {
    const handleKeyDown = (e) => { if (e.key === 'Escape') closeHandler(); };
    const handleStatusChanged = (e) => {
      const detail = e?.detail || {};
      const targetClean = String(detail.orderId || detail.order_no || '').replace(/^#/, '').trim().toLowerCase();
      const currentClean = String(selectedOrderCode || '').replace(/^#/, '').trim().toLowerCase();
      if (targetClean && currentClean && targetClean === currentClean && (detail.status === 'delivered' || detail.stage === 'تم التسليم')) closeHandler();
    };
    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('order_status_changed', handleStatusChanged);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('order_status_changed', handleStatusChanged);
    };
  }, [selectedOrderCode]);

  if (!isVisible || (!data && !isExplicit)) return null;

  const resolveActiveInspector = () => {
    try {
      const u = window.currentUser || JSON.parse(localStorage.getItem('erp_active_user') || 'null');
      return (u && (u.full_name || u.username)) ? String(u.full_name || u.username).trim() : '';
    } catch (_e) { return ''; }
  };

  const handleApprove = async (e) => {
    if (e && typeof e.preventDefault === 'function') e.preventDefault();
    if (submittingQc) return;
    setSubmittingQc(true);
    const cleanOrderNo = String(selectedOrderCode || '').replace(/^#/, '').trim(), targetClean = cleanOrderNo.toLowerCase();
    const isMatch = (i) => i && [i.order_no, i.id, i.production_order_no].some(v => String(v || '').replace(/^#/, '').trim().toLowerCase() === targetClean);
    const readyState = { status: 'ready_for_delivery', stage: 'جاهز للتسليم 📦', production_status: 'ready', tailor_status: 'approved', wage_credited: true, quality_score: 5.0, quality_status: 'passed', progress: 100 };
    const activeInspector = resolveActiveInspector();
    const payload = { order_no: cleanOrderNo, order_id: selectedOrderCode, quality_status: 'passed', production_status: 'ready', progress: 100, inspector_name: activeInspector, tailor_name: tailorName || '', quality_score: 5.0, quality_notes: 'معتمد ومطابق لمواصفات الكوتور الملكية بالكامل', approved_by: activeInspector, status: 'ready_for_delivery', stage: 'جاهز للتسليم 📦' };
    try {
      const s = FactoryService;
      const resp = (s && typeof s.approveQc === 'function')
        ? await s.approveQc(payload)
        : await apiFetch('/api/factory/job-card/approve', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }).then(async r => { const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(r.extractedError || j?.error || 'فشل اعتماد الجودة'); return j; });
      if (resp && resp.success === false) throw new Error(resp.error || 'فشل اعتماد الجودة');
      if (typeof setFactory === 'function') {
        setFactory(prev => {
          let found = false;
          const next = (prev || []).map(item => isMatch(item) ? (found = true, { ...item, ...readyState }) : item);
          return found ? next : [{ id: selectedOrderCode || cleanOrderNo, order_no: cleanOrderNo, customer: data?.customer || data?.customer_name || '', child_name: data?.child_name || '', product: dressModel || data?.product || data?.product_name || '', tailor: tailorName || '', ...readyState }, ...next];
        });
      }
      if (typeof setOrders === 'function') setOrders(prev => (prev || []).map(item => isMatch(item) ? { ...item, ...readyState } : item));
      [reloadOrders, fetchOrders, refreshOrders, onRefresh, window.fetchFactoryOrders, window.fetchOrders].forEach(fn => typeof fn === 'function' && fn());
      ['order_qc_updated', 'orders-updated', 'erp:factoryChanged', 'erp:ordersChanged'].forEach(ev => window.dispatchEvent(new CustomEvent(ev, { detail: payload })));
      setIsVisible(false);
      closeHandler();
      notify('تم اعتماد جودة الفستان بنجاح وتحويله للتسليم 📦', 'success');
    } catch (err) {
      notify(formatApiError ? formatApiError(err) : (err?.message || 'تعذر اعتماد الجودة، يرجى المحاولة لاحقاً'), 'error');
    } finally { setSubmittingQc(false); }
  };

  const handleRework = async (e) => {
    if (e && typeof e.preventDefault === 'function') e.preventDefault();
    if (submittingQc) return;
    if (!reworkActive) { setReworkActive(true); return; }
    setSubmittingQc(true);
    try {
      const s = FactoryService || {};
      const payload = { order_id: selectedOrderCode, order_no: String(selectedOrderCode || '').replace(/^#/, ''), defect_type: defectReason, severity: 'Medium', corrective_action: reworkAction, inspector_name: resolveActiveInspector() };
      const res = s.reworkQc
        ? await s.reworkQc(payload)
        : await apiFetch('/api/factory/job-card/rework', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }).then(async r => { const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(r.extractedError || j?.error || 'فشل إرسال تذكرة التعديل'); return j; });
      if (res && res.success === false) throw new Error(res.error || 'فشل إرسال تذكرة التعديل');
      if (typeof setFactory === 'function') {
        setFactory(prev => (prev || []).map(item => (item.order_no === selectedOrderCode || item.id === selectedOrderCode) ? { ...item, tailor_status: 'rework', wage_credited: false, quality_score: 2.0, stage: 'تعديل وبروفة ✂️', notes: (item.notes || '') + ` | ⚠️ مطلوب تعديل: ${defectReason}` } : item));
      }
      setIsVisible(false);
      closeHandler();
      if (typeof onClose === 'function') onClose();
      notify('⚠ تم رفض الفحص وإصدار تذكرة تعديل وبروفة للخياط بنجاح', 'warning');
    } catch (err) {
      notify(formatApiError ? formatApiError(err) : (err?.message || 'تعذر إصدار تذكرة التعديل'), 'error');
    } finally { setSubmittingQc(false); }
  };

  const setItem = (key, val) => { setChecklist(p => ({ ...p, [key]: val })); if (val === 'fail') setReworkActive(true); };

  return (
    <div onClick={closeHandler} className="fixed inset-0 z-50 flex items-center justify-center p-3 bg-slate-900/60 backdrop-blur-xs animate-fadeIn cursor-pointer" dir="rtl">
      <div onClick={e => e.stopPropagation()} className="lp-crm-portal-card bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-700/90 rounded-[24px] max-w-xl w-full p-5 shadow-2xl text-right max-h-[92vh] overflow-y-auto space-y-3.5 cursor-default">
        <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-slate-700/60">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-slate-900 dark:text-white font-extrabold text-sm">كود الفستان: #{String(selectedOrderCode).replace(/^#/, '')}</span>
              <span className="text-slate-400 text-xs">•</span>
              <span className="text-slate-900 dark:text-white font-extrabold text-sm">{dressModel}</span>
              <span className="text-slate-400 text-xs">•</span>
              <span className="text-slate-900 dark:text-white font-extrabold text-sm">الخياط المسؤول: {tailorName}</span>
            </div>
            <div className="flex items-center gap-2 pt-0.5">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-500/30">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-500 dark:bg-amber-400 animate-pulse" />
                قيد الفحص الفني قبل التسليم
              </span>
            </div>
          </div>
          <button type="button" onClick={(e) => { setIsVisible(false); closeHandler(e); if (typeof onClose === 'function') onClose(); }} className="lp-crm-btn-secondary no-lift w-7 h-7 rounded-full border border-slate-200 dark:border-slate-700 font-bold flex items-center justify-center text-xs cursor-pointer transition">✕</button>
        </div>

        <div className="space-y-2">
          {QC_ITEMS.map(item => {
            const isPass = checklist[item.id] === 'pass';
            return (
              <div key={item.id} className="lp-crm-section-box p-2.5 rounded-2xl bg-slate-50 dark:bg-[#0B132B] border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <h4 className="text-slate-900 dark:text-white font-bold text-xs">{item.title}</h4>
                  <p className="text-slate-500 dark:text-slate-300 text-[11px] mt-0.5 truncate">{item.desc}</p>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <button type="button" onClick={() => setItem(item.id, 'pass')} className={`h-7.5 px-3 rounded-full text-xs font-bold transition cursor-pointer flex items-center gap-1 ${isPass ? 'bg-emerald-600 text-white shadow-xs' : 'bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}`}>✓ Pass</button>
                  <button type="button" onClick={() => setItem(item.id, 'fail')} className={`h-7.5 px-3 rounded-full text-xs font-bold transition cursor-pointer flex items-center gap-1 ${!isPass ? 'bg-rose-600 text-white shadow-xs' : 'bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}`}>⚠ Fail</button>
                </div>
              </div>
            );
          })}
        </div>

        {reworkActive && (
          <div className="p-3 rounded-2xl bg-rose-50/70 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-500/30 space-y-2 animate-fadeIn">
            <span className="text-rose-800 dark:text-white font-bold text-xs block">تفاصيل تذكرة التعديل للخياط (Rework Ticket)</span>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="text-slate-700 dark:text-slate-200 font-bold text-[11px] block mb-1">نوع العيب المرصود</label>
                <select value={defectReason} onChange={e => setDefectReason(e.target.value)} className="w-full h-8 px-2.5 rounded-xl bg-white dark:bg-[#0B132B] border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white text-xs outline-none">
                  <option value="مطابقة المقاسات">📏 مقاسات غير مطابقة للأميرة</option>
                  <option value="سلامة الدرزات والسحاب">🪡 عيب في الدرزات أو السحاب</option>
                  <option value="ثبات الشك والتطريز">✨ عيب في الشك أو التطريز</option>
                  <option value="النظافة والكي">👑 بقعة أو عيب في الكي والقماش</option>
                </select>
              </div>
              <div>
                <label className="text-slate-700 dark:text-slate-200 font-bold text-[11px] block mb-1">الإجراء المطلوب من الخياط</label>
                <input type="text" value={reworkAction} onChange={e => setReworkAction(e.target.value)} className="w-full h-8 px-2.5 rounded-xl bg-white dark:bg-[#0B132B] border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-white text-xs outline-none" />
              </div>
            </div>
          </div>
        )}

        <div className="pt-2 border-t border-slate-200 dark:border-slate-700/60 flex items-center gap-2">
          <button type="button" disabled={submittingQc} onClick={handleApprove} className="flex-1 h-9 rounded-full bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-bold text-xs shadow-md transition flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed">
            <span>{submittingQc ? '⏳' : '✓'}</span><span>{submittingQc ? 'جاري الاعتماد...' : 'اعتماد ومطابق للمواصفات'}</span>
          </button>
          <button type="button" disabled={submittingQc} onClick={handleRework} className="flex-1 h-9 rounded-full bg-gradient-to-r from-rose-600 to-rose-700 hover:from-rose-500 hover:to-rose-600 text-white font-bold text-xs shadow-md transition flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed">
            <span>⚠</span><span>{reworkActive ? 'تأكيد تذكرة التعديل وإرجاع للخياط' : 'رفض / تذكرة تعديل للخياط'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}

export const QualityAssuranceModal = GarmentQualityModal;
export const QualityCheckModal = GarmentQualityModal;
if (!GarmentQualityModal) GarmentQualityModal = GarmentQualityModal;

export default GarmentQualityModal;
