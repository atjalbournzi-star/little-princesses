import React, { useState } from 'react';
import { MarketingAIChat } from './marketing/components/MarketingAIChat.jsx';
import { MarketingCampaignForm } from './marketing/components/MarketingCampaignForm.jsx';
import { MarketingCommandCenter } from './marketing/components/MarketingCommandCenter.jsx';
import { MarketingCustomerIntel } from './marketing/components/MarketingCustomerIntel.jsx';
import { MarketingDailyBrief } from './marketing/components/MarketingDailyBrief.jsx';
import { MarketingHeader } from './marketing/components/MarketingHeader.jsx';
import { MarketingModals } from './marketing/components/MarketingModals.jsx';
import { MarketingNLPIntent } from './marketing/components/MarketingNLPIntent.jsx';
import { MarketingPlatforms } from './marketing/components/MarketingPlatforms.jsx';
import { MarketingProductsAI } from './marketing/components/MarketingProductsAI.jsx';
import { MarketingRecsWeights } from './marketing/components/MarketingRecsWeights.jsx';
import { useMarketingActions } from './marketing/hooks/useMarketingActions.js';
import { useMarketingData } from './marketing/hooks/useMarketingData.js';
import { CurrencyService } from '../services/currencyService.js';

export function Marketing({ campaigns = [], setCampaigns, products = [], accounts = [], showToast, currency }) {
  const [activeTab, setActiveTab] = useState('ads');
  const [selectedCustomerDetail, setSelectedCustomerDetail] = useState(null);
  const [selectedProductDetail, setSelectedProductDetail] = useState(null);
  const [showExportModal, setShowExportModal] = useState(false);
  const [timeframe, setTimeframe] = useState('30d');

  const activeCurrDef = CurrencyService.getActiveCurrencyDef(currency);
  const currLabel = typeof currency === 'object'
    ? (currency.display || currency.symbol || `${activeCurrDef.code} ${activeCurrDef.symbol}`.trim())
    : (currency || `${activeCurrDef.code} ${activeCurrDef.symbol}`.trim());

  const {
    loading, setLoading, search, setSearch, serviceOffline, serviceError,
    localCampaigns, platformsData, matrixData, contentData,
    conversationsData, webhookLogs, dailyBriefData, nlpCommentsData, intentConvsData,
    productsAIData, campaignAttrData, aiRecsData, weightsData,
    executiveKPIs, funnelData, smartAlerts, customerSegments, userPermissions,
    filteredCampaigns, fetchAllMarketingData,
  } = useMarketingData({ campaigns, setCampaigns, showToast, timeframe });

  const {
    campaignName, setCampaignName, platform, setPlatform,
    modelName, setModelName, paymentAccount, setPaymentAccount,
    objective, setObjective, budget, setBudget,
    actualSpend, setActualSpend, status, setStatus, startDate, setStartDate,
    weightsMap, setWeightsMap, chatInput, setChatInput, chatMessages, chatLoading,
    handleSubmitCampaign, handleUpdateCampaign, handleSaveContent,
    handleTogglePlatform, handleSavePlatformAccount, handleAddPlatform,
    handleOAuthConnect, handleTriggerSync, handleApproveRec, handleSaveWeights, handleSendAIChat,
  } = useMarketingActions({ products, platformsData, weightsData, showToast, fetchAllMarketingData, setLoading });

  return (
    <div className="space-y-2.5 select-none animate-fadeIn text-right" dir="rtl">
      <MarketingHeader
        activeTab={activeTab} setActiveTab={setActiveTab}
        timeframe={timeframe} setTimeframe={setTimeframe}
        platformsData={platformsData} userPermissions={userPermissions}
        loading={loading} onSync={handleTriggerSync}
        onOpenExport={() => setShowExportModal(true)}
      />

      {serviceOffline && (
        <div className="rounded-xl border border-rose-300 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 px-3 py-2 flex items-center justify-between gap-2 text-xs text-rose-800 dark:text-rose-200">
          <span className="font-bold">تنبيه: {serviceError || 'خدمة التسويق والنمو (:5002) غير متصلة حالياً  البيانات المعروضة غير محدثة.'}</span>
          <button onClick={fetchAllMarketingData} className="px-2.5 py-1 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-bold text-[11px] shrink-0 cursor-pointer">إعادة المحاولة</button>
        </div>
      )}

      {activeTab === 'command_center' && (
        <MarketingCommandCenter executiveKPIs={executiveKPIs} funnelData={funnelData} smartAlerts={smartAlerts}
          productsAIData={productsAIData} dailyBriefData={dailyBriefData} currLabel={currLabel}
          setSelectedProductDetail={setSelectedProductDetail} />
      )}
      {activeTab === 'customer_intel' && (
        <MarketingCustomerIntel customerSegments={customerSegments} setSelectedCustomerDetail={setSelectedCustomerDetail} />
      )}
      {activeTab === 'ads' && (
        <MarketingCampaignForm products={products} accounts={accounts} platformsData={platformsData} loading={loading}
          campaignName={campaignName} setCampaignName={setCampaignName} platform={platform} setPlatform={setPlatform}
          modelName={modelName} setModelName={setModelName} paymentAccount={paymentAccount} setPaymentAccount={setPaymentAccount}
          objective={objective} setObjective={setObjective} budget={budget} setBudget={setBudget}
          actualSpend={actualSpend} setActualSpend={setActualSpend} status={status} setStatus={setStatus}
          startDate={startDate} setStartDate={setStartDate} handleSubmitCampaign={handleSubmitCampaign}
          handleUpdateCampaign={handleUpdateCampaign} filteredCampaigns={filteredCampaigns || []} search={search} setSearch={setSearch} />
      )}
      {activeTab === 'daily_brief' && <MarketingDailyBrief dailyBriefData={dailyBriefData} />}
      {activeTab === 'products_ai' && (
        <MarketingProductsAI productsAIData={productsAIData} campaignAttrData={campaignAttrData} currLabel={currLabel} />
      )}
      {activeTab === 'nlp_intent' && (
        <MarketingNLPIntent nlpCommentsData={nlpCommentsData} intentConvsData={intentConvsData} conversationsData={conversationsData} />
      )}
      {activeTab === 'recs_weights' && (
        <MarketingRecsWeights aiRecsData={aiRecsData} handleApproveRec={handleApproveRec}
          weightsMap={weightsMap} setWeightsMap={setWeightsMap} handleSaveWeights={handleSaveWeights} />
      )}
      {activeTab === 'ai_chat' && (
        <MarketingAIChat chatMessages={chatMessages} chatLoading={chatLoading}
          chatInput={chatInput} setChatInput={setChatInput} handleSendAIChat={handleSendAIChat} />
      )}
      {['platforms', 'matrix', 'content', 'webhooks'].includes(activeTab) && (
        <MarketingPlatforms activeTab={activeTab} platformsData={platformsData} matrixData={matrixData}
          contentData={contentData} webhookLogs={webhookLogs} campaigns={localCampaigns} products={products}
          handleTogglePlatform={handleTogglePlatform} handleSavePlatformAccount={handleSavePlatformAccount}
          handleAddPlatform={handleAddPlatform} handleOAuthConnect={handleOAuthConnect}
          handleSaveContent={handleSaveContent} currLabel={currLabel} />
      )}

      <MarketingModals showExportModal={showExportModal} setShowExportModal={setShowExportModal}
        selectedCustomerDetail={selectedCustomerDetail} setSelectedCustomerDetail={setSelectedCustomerDetail}
        selectedProductDetail={selectedProductDetail} setSelectedProductDetail={setSelectedProductDetail}
        showToast={showToast} currLabel={currLabel} />
    </div>
  );
}

export const MarketingLayout = Marketing;
export default Marketing;
