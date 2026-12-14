// marketingApi.js  Marketing Campaigns, AI Intelligence & Omnichannel API (ES Module)

const buildErr = (fallback, status, parsed) => ({
  ...(fallback || {}),
  success: false,
  status: status || 0,
  serviceUnavailable: !status || status >= 500,
  error: parsed?.error || parsed?.message || 'خدمة التسويق والنمو (:5002) غير متاحة حالياً',
});

const parseResp = async (r, fallback) => {
  const parsed = await r.json().catch(() => null);
  if (!r.ok || !parsed || typeof parsed !== 'object') return buildErr(fallback, r.status, parsed);
  return parsed;
};

const getJson = (url, fallback) =>
  fetch(url, { silent: true }).then((r) => parseResp(r, fallback)).catch(() => buildErr(fallback, 0, null));

const sendJson = (url, method, body, fallback = {}) =>
  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  }).then((r) => parseResp(r, fallback)).catch(() => buildErr(fallback, 0, null));

export const marketingAPI = {
  getPlatforms: () => getJson('/api/v1/marketing/platforms', { data: [] }),
  createPlatform: (data) => sendJson('/api/v1/marketing/platforms', 'POST', data),
  updatePlatformStatus: (idOrPayload, maybeData) => {
    const payload = typeof idOrPayload === 'object' ? idOrPayload : (maybeData || {});
    const targetId = typeof idOrPayload === 'string'
      ? idOrPayload
      : (payload.platform_id || payload.platform_name || '');
    return sendJson(`/api/v1/marketing/platforms/${encodeURIComponent(targetId)}`, 'PUT', payload);
  },
  getCapabilityMatrix: () => getJson('/api/v1/marketing/capability-matrix', { data: [] }),
  getCampaigns: () => getJson('/api/v1/marketing/campaigns', { data: [] }),
  saveCampaign: (data) => sendJson('/api/v1/marketing/campaigns', 'POST', data),
  updateCampaign: (campaignId, data) =>
    sendJson(`/api/v1/marketing/campaigns/${encodeURIComponent(campaignId)}`, 'PUT', data),
  getContent: () => getJson('/api/v1/marketing/content', { data: [] }),
  saveContent: (data) => sendJson('/api/v1/marketing/content', 'POST', data),
  getDashboard: () => getJson('/api/v1/marketing/dashboard', { data: {} }),
  triggerSync: () => sendJson('/api/v1/marketing/sync', 'POST', {}),
  getComments: () => getJson('/api/v1/marketing/comments', { data: [] }),
  getConversations: () => getJson('/api/v1/marketing/conversations', { data: [] }),
  getWebhooks: () => getJson('/api/v1/marketing/webhooks', { data: [] }),
  getAIScores: () => getJson('/api/v1/marketing/ai/analysis', { data: [] }),
  getNLPComments: () => getJson('/api/v1/marketing/ai/nlp-comments', { data: [], summary: {} }),
  getIntentConversations: () => getJson('/api/v1/marketing/ai/intent-conversations', { data: [] }),
  getProductsIntelligence: () => getJson('/api/v1/marketing/ai/products', { data: [] }),
  getCampaignAttribution: () => getJson('/api/v1/marketing/attribution', { data: [] }),
  getDailyBrief: () => getJson('/api/v1/marketing/ai/daily-brief', { brief: {}, trends: {} }),
  getRecommendations: () => getJson('/api/v1/marketing/ai/recommendations', { data: [] }),
  askAIChat: (question) => sendJson('/api/v1/marketing/ai/chat', 'POST', { question }),
  approveRecommendation: (recId) =>
    sendJson(`/api/v1/marketing/ai/recommendations/${encodeURIComponent(recId)}/approve`, 'POST', {}),
  getWeights: () => getJson('/api/v1/marketing/ai/weights', { data: [], weights: {} }),
  updateWeights: (weights) => sendJson('/api/v1/marketing/ai/weights', 'PUT', { weights }),
  getExecutiveKPIs: (tf = '30d') =>
    getJson(`/api/v1/marketing/executive-kpis?timeframe=${encodeURIComponent(tf)}`, { kpis: {} }),
  getFunnel: () => getJson('/api/v1/marketing/funnel', { funnel: [] }),
  getSmartAlerts: () => getJson('/api/v1/marketing/smart-alerts', { alerts: [] }),
  getCustomerIntelligence: () => getJson('/api/v1/marketing/customer-intelligence', { segments: {} }),
  getPermissions: () =>
    getJson('/api/v1/marketing/permissions', { permissions: { role: 'data_entry', can_change_budget: false } }),
  exportReport: (format, scope) => sendJson('/api/v1/marketing/export', 'POST', { format, scope }),
  getOAuthUrl: (platform) =>
    getJson(`/api/v1/marketing/oauth/${encodeURIComponent(platform)}/authorize`, {}),
};

export default marketingAPI;
