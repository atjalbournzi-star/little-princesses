import React from 'react';
import { AddFeedbackModal } from './AddFeedbackModal.jsx';
import { FeedbackDetailModal } from './FeedbackDetailModal.jsx';
import { QualityCertificateModal } from './QualityCertificateModal.jsx';
import { QualityDrawerAndFormula } from './QualityDrawerAndFormula.jsx';
import { QualityModalsPart1 } from './QualityModalsPart1.jsx';
import { QualityModalsPart2 } from './QualityModalsPart2.jsx';
import { QualityModalsPart3 } from './QualityModalsPart3.jsx';
import { QaCaseHubModal } from './QaCaseHubModal.jsx';

// src/features/feedback/components/FeedbackModalsContainer.jsx
// حاوية النوافذ المنبثقة التفاعلية لمنظومة الجودة والتقييمات

export function FeedbackModalsContainer({
  activeModalType,
  setActiveModalType,
  detailFeedbackItem,
  setDetailFeedbackItem,
  selectedCert,
  setSelectedCert,
  showFormulaModal,
  setShowFormulaModal,
  lineageDrawer,
  setLineageDrawer,
  customers = [],
  orders = [],
  products = [],
  employees = [],
  purchases = [],
  feedbackForm,
  setFeedbackForm,
  handleCreateFeedback,
  masterEvalForm,
  setMasterEvalForm,
  handleCreateMasterEvaluation,
  inspectionForm,
  setInspectionForm,
  handleCreateInspection,
  defectForm,
  setDefectForm,
  handleCreateDefect,
  capaForm,
  setCapaForm,
  handleCreateCAPA,
  complaintForm,
  setComplaintForm,
  handleCreateComplaint,
  returnForm,
  setReturnForm,
  handleCreateReturn,
  metrics,
  currencyDisplay,
  isSubmitting,
  showToast
}) {
  const AddModal = AddFeedbackModal;
  const DetailModal = FeedbackDetailModal;
  const ModalsPart1 = QualityModalsPart1;
  const ModalsPart2 = QualityModalsPart2;
  const ModalsPart3 = QualityModalsPart3;
  const CertModal = QualityCertificateModal;
  const DrawerFormula = QualityDrawerAndFormula;

  return (
    <>
      {AddModal && (
        <AddModal
          isOpen={activeModalType === 'feedback'}
          onClose={() => setActiveModalType(null)}
          customers={customers}
          orders={orders}
          feedbackForm={feedbackForm}
          setFeedbackForm={setFeedbackForm}
          onSubmit={handleCreateFeedback}
          isSubmitting={isSubmitting}
        />
      )}

      {DetailModal && (
        <DetailModal
          feedbackItem={detailFeedbackItem}
          onClose={() => setDetailFeedbackItem(null)}
          showToast={showToast}
        />
      )}

      {ModalsPart1 && (
        <ModalsPart1
          activeModalType={activeModalType}
          onClose={() => setActiveModalType(null)}
          orders={orders}
          products={products}
          customers={customers}
          employees={employees}
          purchases={purchases}
          masterEvalForm={masterEvalForm}
          setMasterEvalForm={setMasterEvalForm}
          onSubmitMasterEval={handleCreateMasterEvaluation}
          inspectionForm={inspectionForm}
          setInspectionForm={setInspectionForm}
          onSubmitInspection={handleCreateInspection}
          isSubmitting={isSubmitting}
        />
      )}

      {ModalsPart2 && (
        <ModalsPart2
          activeModalType={activeModalType}
          onClose={() => setActiveModalType(null)}
          products={products}
          defectForm={defectForm}
          setDefectForm={setDefectForm}
          onSubmitDefect={handleCreateDefect}
          capaForm={capaForm}
          setCapaForm={setCapaForm}
          onSubmitCAPA={handleCreateCAPA}
          currencyDisplay={currencyDisplay}
          isSubmitting={isSubmitting}
        />
      )}

      {ModalsPart3 && (
        <ModalsPart3
          activeModalType={activeModalType}
          onClose={() => setActiveModalType(null)}
          complaintForm={complaintForm}
          setComplaintForm={setComplaintForm}
          onSubmitComplaint={handleCreateComplaint}
          returnForm={returnForm}
          setReturnForm={setReturnForm}
          onSubmitReturn={handleCreateReturn}
          currencyDisplay={currencyDisplay}
          isSubmitting={isSubmitting}
        />
      )}

      {CertModal && (
        <CertModal
          selectedCert={selectedCert}
          onClose={() => { setSelectedCert(null); setActiveModalType(null); }}
        />
      )}

      {DrawerFormula && (
        <DrawerFormula
          showFormulaModal={showFormulaModal}
          onCloseFormula={() => setShowFormulaModal(false)}
          metrics={metrics}
          lineageDrawer={lineageDrawer}
          onCloseLineage={() => setLineageDrawer(null)}
          currencyDisplay={currencyDisplay}
        />
      )}

      <QaCaseHubModal
        isOpen={activeModalType === 'case_hub'}
        onClose={() => setActiveModalType(null)}
        products={products}
        defectForm={defectForm}
        setDefectForm={setDefectForm}
        onSubmitDefect={handleCreateDefect}
        complaintForm={complaintForm}
        setComplaintForm={setComplaintForm}
        onSubmitComplaint={handleCreateComplaint}
        returnForm={returnForm}
        setReturnForm={setReturnForm}
        onSubmitReturn={handleCreateReturn}
        currencyDisplay={currencyDisplay}
        isSubmitting={isSubmitting}
      />
    </>
  );
}

export default FeedbackModalsContainer;
