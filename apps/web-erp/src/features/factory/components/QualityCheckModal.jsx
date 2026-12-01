import React from 'react';
import { QualityAssurance } from '../../QualityAssurance.jsx';
import { QualityAssuranceModal } from './QualityAssurance.jsx';
import { QualityActionModal } from '../../quality/components/QualityActionModal.jsx';

// src/features/factory/components/QualityCheckModal.jsx
// محطة الفحص والرقابة المؤسسية لجودة الأزياء الراقية (Enterprise Apparel QC Inspection Station)

export function QualityCheckModal(props) {
  const Modal = QualityAssuranceModal || QualityActionModal || QualityAssurance;
  if (!Modal || Modal === QualityCheckModal) return null;
  return <Modal {...props} />;
}

export default QualityCheckModal;
