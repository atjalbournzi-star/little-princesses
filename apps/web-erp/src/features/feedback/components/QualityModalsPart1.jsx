import React from 'react';
import { QualityAssurance } from '../../QualityAssurance.jsx';

export function QualityModalsPart1({ activeModalType, onClose, orders = [], products = [], employees = [] }) {
  if (activeModalType !== 'eval' && activeModalType !== 'inspection') return null;
  const Station = QualityAssurance;
  if (!Station) return null;

  return (
    <div className="fixed inset-0 z-50 lp-ws-modal-backdrop backdrop-blur-sm flex items-center justify-center p-4" dir="rtl" onClick={onClose}>
      <div className="lp-ws-modal-card rounded-2xl w-full max-w-5xl max-h-[88vh] overflow-y-auto p-4 space-y-3" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
          <h3 className="text-xs font-extrabold text-slate-900 dark:text-white">محطة الفحص الفني</h3>
          <button type="button" onClick={onClose} className="w-7 h-7 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-bold text-xs cursor-pointer">✕</button>
        </div>
        <Station isOpen={true} onClose={onClose} orders={orders} products={products} employees={employees} />
      </div>
    </div>
  );
}

export default QualityModalsPart1;
