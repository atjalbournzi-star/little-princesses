import { useState, useEffect, useCallback } from 'react';
import { marketingAPI } from '../../../services/api/marketingApi.js';
import { toNum } from '../utils/marketingFormatters.js';

// src/features/marketing/hooks/useMarketingData.js
export function useMarketingData({ campaigns, setCampaigns, showToast, timeframe }) {
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [serviceOffline, setServiceOffline] = useState(false);
  const [serviceError, setServiceError] = useState('');

  const [localCampaigns, setLocalCampaigns] = useState(campaigns || []);
  const [platformsData, setPlatformsData] = useState([]);
  const [matrixData, setMatrixData] = useState([]);
  const [contentData, setContentData] = useState([]);
  const [commentsData, setCommentsData] = useState([]);
  const [conversationsData, setConversationsData] = useState([]);
  const [webhookLogs, setWebhookLogs] = useState([]);
  const [dashboardSummary, setDashboardSummary] = useState(null);

  const [aiScores, setAiScores] = useState([]);
  const [nlpCommentsData, setNlpCommentsData] = useState({ data: [], summary: {} });
  const [intentConvsData, setIntentConvsData] = useState([]);
  const [productsAIData, setProductsAIData] = useState([]);
  const [campaignAttrData, setCampaignAttrData] = useState([]);
  const [dailyBriefData, setDailyBriefData] = useState({ brief: {}, trends: {} });
  const [aiRecsData, setAiRecsData] = useState([]);
  const [weightsData, setWeightsData] = useState({});

  const [executiveKPIs, setExecutiveKPIs] = useState({});
  const [funnelData, setFunnelData] = useState([]);
  const [smartAlerts, setSmartAlerts] = useState([]);
  const [customerSegments, setCustomerSegments] = useState({});
  const [userPermissions, setUserPermissions] = useState({ role: 'data_entry', can_change_budget: false });

  const fetchAllMarketingData = useCallback(async () => {
    setLoading(true);
    try {
      const results = await Promise.allSettled([
        marketingAPI.getPlatforms(),
        marketingAPI.getCapabilityMatrix(),
        marketingAPI.getCampaigns(),
        marketingAPI.getContent(),
        marketingAPI.getComments(),
        marketingAPI.getConversations(),
        marketingAPI.getWebhooks(),
        marketingAPI.getDashboard(),
        marketingAPI.getAIScores(),
        marketingAPI.getNLPComments(),
        marketingAPI.getIntentConversations(),
        marketingAPI.getProductsIntelligence(),
        marketingAPI.getCampaignAttribution(),
        marketingAPI.getDailyBrief(),
        marketingAPI.getRecommendations(),
        marketingAPI.getWeights(),
        marketingAPI.getExecutiveKPIs(timeframe),
        marketingAPI.getFunnel(),
        marketingAPI.getSmartAlerts(),
        marketingAPI.getCustomerIntelligence(),
        marketingAPI.getPermissions(),
      ]);
      const [
        pRes, mRes, cRes, cntRes, cmtRes, convRes, whRes, dRes, aiScRes,
        nlpRes, intRes, prodAiRes, attrRes, dbRes, recRes, wtRes,
        kpiRes, fnRes, altRes, custRes, permRes,
      ] = results.map((r) => (r.status === 'fulfilled' ? r.value : null));

      if (pRes?.success) setPlatformsData(pRes.data || []);
      if (mRes?.success) setMatrixData(mRes.data || []);
      if (cRes?.success) {
        setLocalCampaigns(cRes.data || []);
        if (setCampaigns) setCampaigns(cRes.data || []);
      }
      if (cntRes?.success) setContentData(cntRes.data || []);
      if (cmtRes?.success) setCommentsData(cmtRes.data || []);
      if (convRes?.success) setConversationsData(convRes.data || []);
      if (whRes?.success) setWebhookLogs(whRes.data || []);
      if (dRes?.success) setDashboardSummary(dRes.data || dRes.summary || null);
      if (aiScRes?.success) setAiScores(aiScRes.data || []);
      if (nlpRes?.success) setNlpCommentsData({ data: nlpRes.data || [], summary: nlpRes.summary || {} });
      if (intRes?.success) setIntentConvsData(intRes.data || []);
      if (prodAiRes?.success) setProductsAIData(prodAiRes.data || []);
      if (attrRes?.success) setCampaignAttrData(attrRes.data || []);
      if (dbRes?.success) setDailyBriefData({ brief: dbRes.brief || {}, trends: dbRes.trends || {} });
      if (recRes?.success) setAiRecsData(recRes.data || []);
      if (wtRes?.success && wtRes.weights) setWeightsData(wtRes.weights);
      if (kpiRes?.success) setExecutiveKPIs(kpiRes.kpis || {});
      if (fnRes?.success) setFunnelData(fnRes.funnel || []);
      if (altRes?.success) setSmartAlerts(altRes.alerts || []);
      if (custRes?.success) setCustomerSegments(custRes.segments || {});
      if (permRes?.success) setUserPermissions(permRes.permissions || {});
      const core = [pRes, cRes, dRes, kpiRes, dbRes];
      const anyOk = results.some((r) => r.status === 'fulfilled' && r.value?.success === true);
      const firstFail = core.find((r) => r && (r.serviceUnavailable || r.success === false));
      if (!anyOk && firstFail) {
        const msg = firstFail.error || 'تعذر الاتصال بخدمة التسويق والنمو (:5002)  قد تكون الخدمة متوقفة حالياً';
        setServiceOffline(true); setServiceError(msg);
        if (showToast) showToast(msg, 'error');
      } else {
        setServiceOffline(false); setServiceError('');
      }
    } catch (err) {
      if (showToast) showToast('تعذر جلب بيانات التسويق من الخادم الموحد', 'error');
    } finally {
      setLoading(false);
    }
  }, [setCampaigns, showToast, timeframe]);

  useEffect(() => {
    fetchAllMarketingData();
  }, [fetchAllMarketingData]);

  const q = (search || '').toLowerCase();
  const filteredCampaigns = (localCampaigns || []).filter((c) =>
    !q || (c.campaign_name || '').toLowerCase().includes(q) || (c.platform || '').toLowerCase().includes(q)
  );

  const totalBudget = (localCampaigns || []).reduce((acc, c) => acc + toNum(c.budget, 0), 0);
  const activeCampaignsCount = (localCampaigns || []).filter((c) => ['نشط', 'active', 'Active'].includes(c.status)).length;
  const connectedPlatformsCount = (platformsData || []).filter((p) => p.status === 'connected').length;

  return {
    loading, setLoading, search, setSearch, serviceOffline, serviceError,
    localCampaigns, setLocalCampaigns,
    platformsData, matrixData, contentData,
    commentsData, conversationsData, webhookLogs, dashboardSummary,
    aiScores, nlpCommentsData, intentConvsData,
    productsAIData, campaignAttrData, dailyBriefData, aiRecsData, weightsData,
    executiveKPIs, funnelData, smartAlerts, customerSegments, userPermissions,
    filteredCampaigns, totalBudget, activeCampaignsCount, connectedPlatformsCount,
    fetchAllMarketingData,
  };
}

export default useMarketingData;
