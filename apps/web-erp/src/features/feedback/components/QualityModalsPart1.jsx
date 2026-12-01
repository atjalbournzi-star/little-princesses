import React from 'react';
import { QualityAssurance } from '../../QualityAssurance.jsx';

// src/features/feedback/components/QualityModalsPart1.jsx
// محطة الفحص والرقابة المؤسسية لجودة الأزياء (Quality Modals Adapter)

export function QualityModalsPart1({
  activeModalType,
  onClose,
  orders = [],
  products = [],
  customers = [],
  employees = [],
  purchases = [],
  isSubmitting
}) {
  const Station = QualityAssurance;

  return (
    <React.Fragment>
      {(activeModalType === 'eval' || activeModalType === 'inspection') && Station && (
        <Station
          isOpen={true}
          onClose={onClose}
          orders={orders}
          products={products}
          employees={employees}
        />
      )}
    </React.Fragment>
  );
}

export default QualityModalsPart1;
