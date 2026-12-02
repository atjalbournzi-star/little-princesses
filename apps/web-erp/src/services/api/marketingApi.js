// marketingApi.js — Marketing Campaigns, AI Intelligence & Omnichannel API (ES Module)

const safeJson = (r, fallback) => r.json().catch(() => fallback);
const getJson = (url, fallback) => fetch(url).then((r) => safeJson(r, fallback)).catch(() => fallback);
const sendJson = (url, method, body, fallback = { success: false }) =>
  fetch(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  }).then((r) => safeJson(r, fallback)).catch(() => fallback);

export const marketingAPI = {
  getPlatforms: () => getJson('/api/v1/marketing/platforms', { success: true, data: [] }),
  createPlatform: (data) => sendJson('/api/v1/marketing/platforms', 'POST', data),
  updatePlatformStatus: (idOrPayload, maybeData) => {
    const payload = typeof idOrPayload === 'object' ? idOrPayload : (maybeData || {});
    const targetId = typeof idOrPayload === 'string'
      ? idOrPayload
      : (payload.platform_id || payload.platform_name || '');
    return sendJson(`/api/v1/marketing/platforms/${encodeURIComponent(targetId)}`, 'PUT', payload);
  },
  getCapabilityMatrix: () => getJson('/api/v1/marketing/capability-matrix', { success: true, data: [] }),
  getCampaigns: () => getJson('/api/v1/marketing/campaigns', { success: true, data: [] }),
  saveCampaign: (data) => sendJson('/api/v1/marketing/campaigns', 'POST', data),
  updateCampaign: (campaignId, data) =>
    sendJson(`/api/v1/marketing/campaigns/${encodeURIComponent(campaignId)}`, 'PUT', data),
  getContent: () => getJson('/api/v1/marketing/content', { success: true, data: [] }),
  saveContent: (data) => sendJson('/api/v1/marketing/content', 'POST', data),
  getDashboard: () => getJson('/api/v1/marketing/dashboard', { success: true, data: {} }),
  triggerSync: () => sendJson('/api/v1/marketing/sync', 'POST', {}),
  getComments: () => getJson('/api/v1/marketing/comments', { success: true, data: [] }),
  getConversations: () => getJson('/api/v1/marketing/conversations', { success: true, data: [] }),
  getWebhooks: () => getJson('/api/v1/marketing/webhooks', { success: true, data: [] }),
  getAIScores: () => getJson('/api/v1/marketing/ai/analysis', { success: true, data: [] }),
  getNLPComments: () => getJson('/api/v1/marketing/ai/nlp-comments', { success: true, data: [], summary: {} }),
  getIntentConversations: () => getJson('/api/v1/marketing/ai/intent-conversations', { success: true, data: [] }),
  getProductsIntelligence: () => getJson('/api/v1/marketing/ai/products', { success: true, data: [] }),
  getCampaignAttribution: () => getJson('/api/v1/marketing/attribution', { success: true, data: [] }),
  getDailyBrief: () => getJson('/api/v1/marketing/ai/daily-brief', { success: true, brief: {}, trends: {} }),
  getRecommendations: () => getJson('/api/v1/marketing/ai/recommendations', { success: true, data: [] }),
  askAIChat: (question) => sendJson('/api/v1/marketing/ai/chat', 'POST', { question }),
  approveRecommendation: (recId) =>
    sendJson(`/api/v1/marketing/ai/recommendations/${encodeURIComponent(recId)}/approve`, 'POST', {}),
  getWeights: () => getJson('/api/v1/marketing/ai/weights', { success: true, data: [], weights: {} }),
  updateWeights: (weights) => sendJson('/api/v1/marketing/ai/weights', 'PUT', { weights }),
  getExecutiveKPIs: (tf = '30d') =>
    getJson(`/api/v1/marketing/executive-kpis?timeframe=${encodeURIComponent(tf)}`, { success: true, kpis: {} }),
  getFunnel: () => getJson('/api/v1/marketing/funnel', { success: true, funnel: [] }),
  getSmartAlerts: () => getJson('/api/v1/marketing/smart-alerts', { success: true, alerts: [] }),
  getCustomerIntelligence: () => getJson('/api/v1/marketing/customer-intelligence', { success: true, segments: {} }),
  getPermissions: () =>
    getJson('/api/v1/marketing/permissions', { success: true, permissions: { role: 'data_entry', can_change_budget: false } }),
  exportReport: (format, scope) => sendJson('/api/v1/marketing/export', 'POST', { format, scope }),
  getOAuthUrl: (platform) =>
    getJson(`/api/v1/marketing/oauth/${encodeURIComponent(platform)}/authorize`, { success: false }),
};

export default marketingAPI;
