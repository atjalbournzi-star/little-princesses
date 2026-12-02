import React, { useState } from 'react';
import { MarketingAIChat } from './marketing/components/MarketingAIChat.jsx';
import { MarketingCampaignForm } from './marketing/components/MarketingCampaignForm.jsx';
import { MarketingCommandCenter } from './marketing/components/MarketingCommandCenter.jsx';
import { MarketingCustomerIntel } from './marketing/components/MarketingCustomerIntel.jsx';
import { MarketingDailyBrief } from './marketing/components/MarketingDailyBrief.jsx';
import { MarketingModals } from './marketing/components/MarketingModals.jsx';
import { MarketingNLPIntent } from './marketing/components/MarketingNLPIntent.jsx';
import { MarketingPlatforms } from './marketing/components/MarketingPlatforms.jsx';
import { MarketingProductsAI } from './marketing/components/MarketingProductsAI.jsx';
import { MarketingRecsWeights } from './marketing/components/MarketingRecsWeights.jsx';
import { useMarketingActions } from './marketing/hooks/useMarketingActions.js';
import { useMarketingData } from './marketing/hooks/useMarketingData.js';
import { CurrencyService } from '../services/currencyService.js';

const TABS = [
  { id: 'ads', label: 'الحملات الإعلانية' },
  { id: 'command_center', label: 'مركز القيادة KPIs' },
  { id: 'content', label: 'المحتوى والمنشورات' },
  { id: 'platforms', label: 'المنصات' },
  { id: 'matrix', label: 'مصفوفة القدرات' },
  { id: 'nlp_intent', label: 'التعليقات والمحادثات' },
  { id: 'customer_intel', label: 'ذكاء العملاء' },
  { id: 'products_ai', label: 'تحليلات المنتجات' },
  { id: 'daily_brief', label: 'الموجز اليومي' },
  { id: 'recs_weights', label: 'التوصيات والأوزان' },
  { id: 'ai_chat', label: 'مساعد AI' },
  { id: 'webhooks', label: 'Webhooks' },
];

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
    loading, setLoading, search, setSearch,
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
    <div className="space-y-1.5 select-none animate-fadeIn">
      <div className="h-8 min-h-[32px] px-2.5 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-lg flex items-center justify-between gap-2 shrink-0 select-none">
        <div className="flex items-center gap-1.5 shrink-0">
          <h1 className="text-xs font-bold text-slate-900 dark:text-white tracking-tight">التسويق ونمو الأعمال</h1>
          <span className="text-[10px] text-slate-500 dark:text-slate-400 font-mono hidden sm:inline">(Marketing Suite)</span>
        </div>
        <div className="flex items-center gap-1 overflow-x-auto">
          {(platformsData || []).map((p) => (
            <span key={p.platform_id || p.platform_name} className={`h-5.5 px-1.5 rounded-md text-[10px] font-bold flex items-center gap-1 border shrink-0 ${
              p.status === 'connected'
                ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border-slate-200 dark:border-slate-700'
            }`}>
              <span className={`w-1.5 h-1.5 rounded-full ${p.status === 'connected' ? 'bg-emerald-500' : 'bg-slate-400'}`} />
              <span>{p.platform_name}</span>
            </span>
          ))}
          <button onClick={() => setShowExportModal(true)} className="h-5.5 px-2 rounded-md bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-[10px] font-bold border border-slate-200 dark:border-slate-700/60 flex items-center gap-1 transition cursor-pointer shrink-0">
            <span>تصدير</span>
          </button>
        </div>
      </div>

      <div className="h-8 min-h-[32px] px-2 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-lg flex items-center justify-between gap-1.5 shrink-0 select-none">
        <div className="flex items-center gap-1">
          <span className="text-[11px] font-bold text-slate-800 dark:text-white ml-1">المدى الزمني:</span>
          {[{ id: 'today', label: 'اليوم' }, { id: '7d', label: '7 أيام' }, { id: '30d', label: '30 يوم' }, { id: '90d', label: '90 يوم' }].map((tf) => (
            <button key={tf.id} onClick={() => setTimeframe(tf.id)}
              className={`h-6 px-2.5 rounded-md text-[11px] font-bold transition-all cursor-pointer ${
                timeframe === tf.id ? 'bg-pink-600 text-white shadow-xs' : 'text-slate-800 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800/60'
              }`}>{tf.label}</button>
          ))}
        </div>
        <div className="flex items-center gap-2 text-[10.5px] font-medium text-slate-600 dark:text-slate-300">
          <span className="font-mono">الصلاحية: <strong className="text-slate-900 dark:text-white font-bold">{userPermissions?.role || '—'}</strong></span>
        </div>
      </div>

      <div className="h-8 min-h-[32px] px-1 bg-white dark:bg-[#111C38] border border-slate-200 dark:border-slate-800 rounded-lg flex items-center gap-1 overflow-x-auto custom-scrollbar select-none shrink-0">
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setActiveTab(t.id)}
            className={`h-6 px-2.5 rounded-md text-[11px] font-bold transition-all whitespace-nowrap cursor-pointer shrink-0 ${
              activeTab === t.id ? 'bg-pink-600 text-white shadow-xs' : 'text-slate-800 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800/60'
            }`}>{t.label}</button>
        ))}
        <button onClick={handleTriggerSync} disabled={loading} className="h-6 px-2.5 rounded-md font-bold text-[10.5px] bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-slate-800 dark:text-slate-200 border border-slate-200 dark:border-slate-700/60 transition flex items-center gap-1 cursor-pointer shrink-0 disabled:opacity-50 ml-auto">
          <span>مزامنة</span>
        </button>
      </div>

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
