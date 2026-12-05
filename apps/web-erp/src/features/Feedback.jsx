import React, { useState } from 'react';
import { QualityAssurance } from './QualityAssurance.jsx';
import { FeedbackCapaTab } from './feedback/components/FeedbackCapaTab.jsx';
import { FeedbackComplaintsReturnsTab } from './feedback/components/FeedbackComplaintsReturnsTab.jsx';
import { FeedbackExecutiveTab } from './feedback/components/FeedbackExecutiveTab.jsx';
import { FeedbackFilterBar } from './feedback/components/FeedbackFilterBar.jsx';
import { FeedbackHeader } from './feedback/components/FeedbackHeader.jsx';
import { FeedbackList } from './feedback/components/FeedbackList.jsx';
import { FeedbackModalsContainer } from './feedback/components/FeedbackModalsContainer.jsx';
import { FeedbackOperationsViews } from './feedback/components/FeedbackOperationsViews.jsx';
import { FeedbackProfilesTab } from './feedback/components/FeedbackProfilesTab.jsx';
import { FeedbackStandardsTab } from './feedback/components/FeedbackStandardsTab.jsx';
import { FeedbackStatsView } from './feedback/components/FeedbackStatsView.jsx';
import { FeedbackTeamTab } from './feedback/components/FeedbackTeamTab.jsx';
import { useFeedbackActions } from './feedback/hooks/useFeedbackActions.js';
import { useFeedbackData } from './feedback/hooks/useFeedbackData.js';

// src/features/Feedback.jsx
// المكون المجمع الرئيسي لمنظومة إدارة الجودة والمعلومات الذكية وتقييمات العملاء
export function Feedback({ 
  feedback = [], setFeedback, customers = [], setCustomers, products = [],
  orders = [], setOrders, factory = [], setFactory, inventory = [],
  purchases = [], expenses = [], setExpenses, journal = [], setJournal,
  employees = [], campaigns = [], showToast, currency 
}) {
  const useData = useFeedbackData || (() => ({}));
  const useActions = useFeedbackActions || (() => ({}));

  const data = useData({ feedback, setFeedback, orders, factory, expenses, purchases, products, employees, currency });
  const actions = useActions({
    feedback, setFeedback, masterEvaluations: data.masterEvaluations, setMasterEvaluations: data.setMasterEvaluations,
    inspections: data.inspections, setInspections: data.setInspections, defects: data.defects, setDefects: data.setDefects,
    complaints: data.complaints, setComplaints: data.setComplaints, returns: data.returns, setReturns: data.setReturns,
    correctiveActions: data.correctiveActions, setCorrectiveActions: data.setCorrectiveActions,
    setActiveModalType: data.setActiveModalType, showToast
  });

  const [detailFeedbackItem, setDetailFeedbackItem] = useState(null);

  const Header = FeedbackHeader;
  const FilterBar = FeedbackFilterBar;
  const StatsView = FeedbackStatsView;
  const List = FeedbackList;
  const ExecTab = FeedbackExecutiveTab;
  const ProfilesTab = FeedbackProfilesTab;
  const TeamTab = FeedbackTeamTab;
  const OpsViews = FeedbackOperationsViews;
  const ComplaintsTab = FeedbackComplaintsReturnsTab;
  const CapaTab = FeedbackCapaTab;
  const StandardsTab = FeedbackStandardsTab;
  const ModalsContainer = FeedbackModalsContainer;

  return (
    <div className="space-y-1.5 animate-fadeIn text-right select-none" dir="rtl">
      {Header && (
        <Header
          metrics={data.metrics} purchases={purchases} currencyDisplay={data.currencyDisplay}
          timeframe={data.timeframe} setTimeframe={data.setTimeframe}
          onOpenModal={data.setActiveModalType}
          onShowFormula={() => data.setShowFormulaModal(true)}
          onShowLineage={data.setLineageDrawer}
        />
      )}

      {StatsView && (
        <StatsView
          alerts={data.prioritizedAlerts}
          onTriggerCapa={alert => {
            actions.setCapaForm(prev => ({ ...prev, problem: alert.title, action_description: alert.actionLabel }));
            data.setActiveModalType('capa');
          }}
        />
      )}

      {FilterBar && (
        <FilterBar
          activeTab={data.activeTab} setActiveTab={data.setActiveTab}
          search={data.search} setSearch={data.setSearch}
          filterStatus={data.filterStatus} setFilterStatus={data.setFilterStatus}
        />
      )}

      {/* 1. التبويب الأول: محطة الفحص الفني */}
      {data.activeTab === 'qc_station' && (
        QualityAssurance ? (
          <QualityAssurance 
            orders={orders} setOrders={setOrders} factory={factory} setFactory={setFactory} 
            employees={employees} customers={customers} showToast={showToast} currency={currency} 
          />
        ) : (
          <div className="p-8 text-center text-slate-400">جاري تحميل محطة الفحص الفني للأزياء...</div>
        )
      )}

      {/* 2. التبويب الثاني: سجل عمليات الفحص والعيوب */}
      {data.activeTab === 'inspections' && OpsViews && (
        <OpsViews
          activeTab="inspections" inspections={data.inspections} defects={data.defects} currencyDisplay={data.currencyDisplay}
          onOpenModal={data.setActiveModalType}
          onOpenCertModal={insp => { data.setSelectedCert(insp); data.setActiveModalType('certificate'); }}
        />
      )}

      {/* 3. التبويب الثالث: أداء الكادر ومراحل الورشة */}
      {data.activeTab === 'team' && TeamTab && (
        <TeamTab activeTab="team" tailorQualityProfiles={data.tailorQualityProfiles} departmentQualityScores={data.departmentQualityScores} />
      )}

      {/* 4. التبويب الرابع: جودة الخامات والموردين */}
      {data.activeTab === 'materials' && ProfilesTab && (
        <ProfilesTab activeTab="materials" fabricQualityProfiles={data.fabricQualityProfiles} />
      )}

      {/* 5. الشكاوى والمرتجعات */}
      {(data.activeTab === 'complaints' || data.activeTab === 'returns') && ComplaintsTab && (
        <ComplaintsTab
          activeTab={data.activeTab} complaints={data.complaints} returns={data.returns}
          currencyDisplay={data.currencyDisplay} onOpenModal={data.setActiveModalType}
          onUpdateComplaintStatus={actions.handleUpdateComplaintStatus}
          onUpdateReturnStatus={actions.handleUpdateReturnStatus}
        />
      )}

      {/* 6. خطط الإجراءات التصحيحية والوقائية CAPA */}
      {data.activeTab === 'capa' && CapaTab && (
        <CapaTab
          correctiveActions={data.correctiveActions} onOpenModal={data.setActiveModalType}
          onUpdateCAPAStatus={actions.handleUpdateCAPAStatus}
        />
      )}

      {ModalsContainer && (
        <ModalsContainer
          activeModalType={data.activeModalType} setActiveModalType={data.setActiveModalType}
          detailFeedbackItem={detailFeedbackItem} setDetailFeedbackItem={setDetailFeedbackItem}
          selectedCert={data.selectedCert} setSelectedCert={data.setSelectedCert}
          showFormulaModal={data.showFormulaModal} setShowFormulaModal={data.setShowFormulaModal}
          lineageDrawer={data.lineageDrawer} setLineageDrawer={data.setLineageDrawer}
          customers={customers} orders={orders} products={products} employees={employees} purchases={purchases}
          feedbackForm={actions.feedbackForm} setFeedbackForm={actions.setFeedbackForm} handleCreateFeedback={actions.handleCreateFeedback}
          masterEvalForm={actions.masterEvalForm} setMasterEvalForm={actions.setMasterEvalForm} handleCreateMasterEvaluation={actions.handleCreateMasterEvaluation}
          inspectionForm={actions.inspectionForm} setInspectionForm={actions.setInspectionForm} handleCreateInspection={actions.handleCreateInspection}
          defectForm={actions.defectForm} setDefectForm={actions.setDefectForm} handleCreateDefect={actions.handleCreateDefect}
          capaForm={actions.capaForm} setCapaForm={actions.setCapaForm} handleCreateCAPA={actions.handleCreateCAPA}
          complaintForm={actions.complaintForm} setComplaintForm={actions.setComplaintForm} handleCreateComplaint={actions.handleCreateComplaint}
          returnForm={actions.returnForm} setReturnForm={actions.setReturnForm} handleCreateReturn={actions.handleCreateReturn}
          metrics={data.metrics} currencyDisplay={data.currencyDisplay} isSubmitting={actions.isSubmitting} showToast={showToast}
        />
      )}
    </div>
  );
}

export default Feedback;
