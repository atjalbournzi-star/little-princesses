import React from 'react';
import { QualityAssuranceModal } from './factory/components/QualityAssurance.jsx';
import { QualityCheckModal } from './factory/components/QualityCheckModal.jsx';
import { QualityActionModal } from './quality/components/QualityActionModal.jsx';
import { QualityGateCards } from './quality/components/QualityGateCards.jsx';
import { QualityLiveQueueTable } from './quality/components/QualityLiveQueueTable.jsx';
import { useQualityStationActions } from './quality/hooks/useQualityStationActions.js';
import { useQualityStationData } from './quality/hooks/useQualityStationData.js';

// src/features/QualityAssurance.jsx
// محطة الفحص والرقابة المؤسسية لجودة الأزياء الراقية (Enterprise Apparel QC Station - Odoo/SAP PLM Style)

export function QualityAssurance(props) {
  // استخدام الـ Hooks المعيارية لإدارة البيانات والعمليات
  const useData = useQualityStationData;
  const useActions = useQualityStationActions;
  const stationData = useData ? useData(props) : {};
  const stationActions = useActions ? useActions({ ...props, ...stationData }) : {};

  const GateCards = QualityGateCards;
  const LiveQueueTable = QualityLiveQueueTable;
  const ActionModal = QualityActionModal;

  // دعم الاستدعاء كمودال منفرد في حال تم تمرير qcModalData مباشرة من شاشة أخرى
  const LegacyModal = QualityAssuranceModal || QualityCheckModal;
  if (props.qcModalData && LegacyModal && LegacyModal !== QualityAssurance) {
    return <LegacyModal {...props} />;
  }

  return (
    <div className="space-y-1.5 animate-fadeIn text-right pb-1 select-none" dir="rtl">
      {/* 1. بوابات التفتيش الفني الثلاث (The 3 Operational Inspection Gate Cards) */}
      {GateCards && (
        <GateCards
          activeGate={stationData.activeGate}
          setActiveGate={stationData.setActiveGate}
          queue={stationData.queue}
        />
      )}

      {/* 2. طابور فحص القطع الفعلي عالي الكثافة (Live Inspection Queue Table) */}
      {LiveQueueTable && (
        <LiveQueueTable
          filteredQueue={stationData.filteredQueue}
          activeGate={stationData.activeGate}
          setActiveGate={stationData.setActiveGate}
          searchQuery={stationData.searchQuery}
          setSearchQuery={stationData.setSearchQuery}
          onRefreshQueue={stationData.refreshStats}
          onStartInspection={stationActions.handleStartInspection}
        />
      )}

      {/* 4. نافذة الفحص الفني واعتماد الجودة أو إصدار تذكرة التعديل (Direct Action Modal) */}
      {stationData.selectedInspection && ActionModal && (
        <ActionModal
          item={stationData.selectedInspection}
          onClose={stationActions.handleCloseInspection}
          isSubmitting={stationActions.isSubmitting}
          showReworkDrawer={stationActions.showReworkDrawer}
          setShowReworkDrawer={stationActions.setShowReworkDrawer}
          defectReason={stationActions.defectReason}
          setDefectReason={stationActions.setDefectReason}
          reworkAction={stationActions.reworkAction}
          setReworkAction={stationActions.setReworkAction}
          reworkHours={stationActions.reworkHours}
          setReworkHours={stationActions.setReworkHours}
          onApprove={stationActions.handleApproveInspection}
          onRework={stationActions.handleReworkInspection}
        />
      )}
    </div>
  );
}

export const QualityAssuranceStation = QualityAssurance;

export default QualityAssurance;
