import React from 'react';
import { QualityAssurance } from '../../QualityAssurance.jsx';
import AppModal from '../../../components/ui/AppModal.jsx';

export function QualityModalsPart1({ activeModalType, onClose, orders = [], products = [], employees = [] }) {
  if (activeModalType !== 'eval' && activeModalType !== 'inspection') return null;
  const Station = QualityAssurance;
  if (!Station) return null;

  return (
    <AppModal
      isOpen={true}
      onClose={onClose}
      variant="workspace"
      size="max-w-5xl"
      backdropClassName="backdrop-blur-sm"
      panelClassName="max-h-[88vh] overflow-y-auto p-4 space-y-3"
      headerClassName="pb-2"
      title="محطة الفحص الفني"
      titleClassName="text-xs font-extrabold"
      closeBtnClassName="w-7 h-7 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-bold text-xs cursor-pointer"
      closeIcon="✕"
    >
      <Station isOpen={true} onClose={onClose} orders={orders} products={products} employees={employees} />
    </AppModal>
  );
}

export default QualityModalsPart1;
