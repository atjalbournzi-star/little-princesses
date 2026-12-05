import React from 'react';
import { QaDefectForm } from './QaDefectForm.jsx';
import AppModal from '../../../components/ui/AppModal';

// src/features/feedback/components/QualityModalsPart2.jsx
// نوافذ تسجيل عيوب الجودة وإجراءات التصحيح والوقاية (CAPA)

export function QualityModalsPart2({
  activeModalType,
  onClose,
  products = [],
  defectForm,
  setDefectForm,
  onSubmitDefect,
  capaForm,
  setCapaForm,
  onSubmitCAPA,
  currencyDisplay,
  isSubmitting,
}) {
  const inputStyle = { backgroundColor: 'var(--lp-ws-surface)', borderColor: 'var(--lp-ws-input-border)', color: 'var(--lp-ws-text)' };

  return (
    <>
      {activeModalType === 'defect' && (
        <AppModal onClose={onClose} variant="workspace" size="xl" panelClassName="p-6 space-y-4 max-h-[90vh] overflow-y-auto" headerClassName="pb-3" headerStyle={{ borderColor: 'var(--lp-ws-border)' }} title="تسجيل عيب جودة وتكلفة الإصلاح (Quality Defect)">
            <QaDefectForm
              products={products}
              defectForm={defectForm}
              setDefectForm={setDefectForm}
              onSubmit={onSubmitDefect}
              onCancel={onClose}
              currencyDisplay={currencyDisplay}
              isSubmitting={isSubmitting}
            />
        </AppModal>
      )}

      {activeModalType === 'capa' && (
        <AppModal onClose={onClose} variant="workspace" size="xl" panelClassName="p-6 space-y-4 max-h-[90vh] overflow-y-auto" headerClassName="pb-3" headerStyle={{ borderColor: 'var(--lp-ws-border)' }} title="تسجيل إجراء تصحيحي ووقائي (CAPA)">
            <form onSubmit={onSubmitCAPA} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>المشكلة المرصودة</label>
                <input type="text" value={capaForm.problem} onChange={(e) => setCapaForm({ ...capaForm, problem: e.target.value })} className="w-full h-10 px-3 rounded-xl border outline-none" style={inputStyle} required placeholder="وصف المشكلة بدقة..." />
              </div>
              <div>
                <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>السبب الجذري للمشكلة (Root Cause)</label>
                <input type="text" value={capaForm.root_cause} onChange={(e) => setCapaForm({ ...capaForm, root_cause: e.target.value })} className="w-full h-10 px-3 rounded-xl border outline-none" style={inputStyle} placeholder="السبب الجذري..." />
              </div>
              <div>
                <label className="block font-semibold mb-1.5" style={{ color: 'var(--lp-ws-text)' }}>الإجراء المعتمد لتفادي التكرار</label>
                <textarea rows="3" value={capaForm.action_description} onChange={(e) => setCapaForm({ ...capaForm, action_description: e.target.value })} className="w-full p-3 rounded-xl border outline-none resize-none" style={inputStyle} required placeholder="خطوات الإجراء الوقائي..." />
              </div>
              <div className="flex justify-end gap-2.5 pt-2 border-t" style={{ borderColor: 'var(--lp-ws-border)' }}>
                <button type="button" onClick={onClose} className="px-5 py-2.5 rounded-xl border font-bold text-xs cursor-pointer" style={{ backgroundColor: 'var(--lp-ws-surface-muted)', borderColor: 'var(--lp-ws-border)', color: 'var(--lp-ws-text-muted)' }}>إلغاء</button>
                <button type="submit" disabled={isSubmitting} className="lp-brand-cta px-6 py-2.5 rounded-xl font-bold text-xs shadow-xs cursor-pointer disabled:opacity-50">
                  {isSubmitting ? 'جاري الحفظ...' : 'اعتماد الإجراء الوقائي (CAPA)'}
                </button>
              </div>
            </form>
        </AppModal>
      )}
    </>
  );
}

export default QualityModalsPart2;
