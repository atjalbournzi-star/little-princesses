import { useState, useEffect } from 'react';
import { TODAY_STR_ISO } from '../../../config/constants.js';
import { marketingAPI } from '../../../services/api/marketingApi.js';
import { toNum } from '../utils/marketingFormatters.js';

const DEFAULT_WEIGHTS = {
  like: '', comment: '', save: '', share: '',
  profile_visit: '', message: '', lead: '', order: '',
  hot_lead_min: '', high_intent_min: '', med_intent_min: '', low_intent_min: '',
};

export function useMarketingActions({
  products, platformsData, weightsData, showToast, fetchAllMarketingData, setLoading,
}) {
  const [campaignName, setCampaignName] = useState('');
  const [platform, setPlatform] = useState('');
  const [modelName, setModelName] = useState('');
  const [paymentAccount, setPaymentAccount] = useState('');
  const [objective, setObjective] = useState('مبيعات مباشرة');
  const [budget, setBudget] = useState('');
  const [actualSpend, setActualSpend] = useState('');
  const [status, setStatus] = useState('نشط');
  const [startDate, setStartDate] = useState(
    typeof TODAY_STR_ISO !== 'undefined' ? TODAY_STR_ISO : new Date().toISOString().slice(0, 10)
  );
  const [weightsMap, setWeightsMap] = useState(DEFAULT_WEIGHTS);
  const [chatInput, setChatInput] = useState('');
  const [chatMessages, setChatMessages] = useState([
    { sender: 'ai', text: 'أهلاً بك! أنا مدير التسويق والذكاء الاصطناعي — يمكنك سؤالي عن الحملات، المنتجات، والـ ROAS الفعلي.' },
  ]);
  const [chatLoading, setChatLoading] = useState(false);

  useEffect(() => {
    if (!platform && Array.isArray(platformsData) && platformsData.length > 0) {
      setPlatform(platformsData[0].platform_name || '');
    }
  }, [platform, platformsData]);

  useEffect(() => {
    if (weightsData && Object.keys(weightsData).length > 0) {
      setWeightsMap((prev) => ({ ...prev, ...weightsData }));
    }
  }, [weightsData]);

  const handleSubmitCampaign = async (e) => {
    e.preventDefault();
    if (!campaignName.trim()) return showToast('اسم الحملة مطلوب ⚠️', 'error');
    if (budget === '' || toNum(budget, -1) < 0) return showToast('الميزانية المطلوبة غير صالحة ⚠️', 'error');
    setLoading(true);
    const selectedProd = (products || []).find((p) => p.name === modelName || p.model_name === modelName);
    const payload = {
      campaign_name: campaignName.trim(),
      platform: platform || platformsData?.[0]?.platform_name || 'Instagram',
      product_id: selectedProd ? selectedProd.id : null,
      product_name_snapshot: selectedProd ? (selectedProd.name || selectedProd.model_name) : null,
      payment_account: paymentAccount || null,
      objective,
      budget: String(toNum(budget, 0)),
      actual_spend: String(toNum(actualSpend, 0)),
      start_date: startDate,
      status,
    };
    try {
      const res = await marketingAPI.saveCampaign(payload);
      if (res?.success) {
        showToast(res.message || 'تم إطلاق وتسجيل الحملة بنجاح');
        fetchAllMarketingData();
        setCampaignName('');
        setBudget('');
        setActualSpend('');
      } else {
        showToast('خطأ: ' + (res?.error || res?.message || 'تعذر حفظ الحملة'), 'error');
      }
    } catch {
      showToast('حدث خطأ أثناء الاتصال بالخادم', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateCampaign = async (campaignId, patch) => {
    setLoading(true);
    try {
      const res = await marketingAPI.updateCampaign(campaignId, patch);
      if (res?.success) {
        showToast(res.message || 'تم تحديث الحملة بنجاح');
        fetchAllMarketingData();
      } else {
        showToast(res?.error || 'تعذر تحديث الحملة', 'error');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSaveContent = async (payload) => {
    setLoading(true);
    try {
      const res = await marketingAPI.saveContent(payload);
      if (res?.success) {
        showToast(res.message || 'تم حفظ المحتوى ومؤشرات الأداء بنجاح');
        fetchAllMarketingData();
        return true;
      }
      showToast(res?.error || 'تعذر حفظ المحتوى', 'error');
      return false;
    } finally {
      setLoading(false);
    }
  };

  const handleTogglePlatform = async (platOrName, currentStatus, accountName) => {
    const isObj = typeof platOrName === 'object' && platOrName !== null;
    const platId = isObj ? (platOrName.platform_id || platOrName.platform_name) : platOrName;
    const nextStatus = currentStatus === 'connected' ? 'disconnected' : 'connected';
    const res = await marketingAPI.updatePlatformStatus(platId, {
      status: nextStatus,
      ...(accountName !== undefined ? { account_name: accountName } : {}),
    });
    if (res?.success) {
      showToast(res.message || 'تم تحديث حالة المنصة');
      fetchAllMarketingData();
    } else {
      showToast(res?.error || 'تعذر تغيير حالة المنصة', 'error');
    }
  };

  const handleSavePlatformAccount = async (plat, accountName) => {
    const platId = plat?.platform_id || plat?.platform_name;
    const res = await marketingAPI.updatePlatformStatus(platId, { account_name: accountName });
    if (res?.success) {
      showToast(res.message || 'تم حفظ اسم الحساب');
      fetchAllMarketingData();
    } else {
      showToast(res?.error || 'تعذر حفظ اسم الحساب', 'error');
    }
  };

  const handleAddPlatform = async (data) => {
    const res = await marketingAPI.createPlatform(data);
    if (res?.success) {
      showToast(res.message || 'تمت إضافة المنصة بنجاح');
      fetchAllMarketingData();
      return true;
    }
    showToast(res?.error || 'تعذر إضافة المنصة', 'error');
    return false;
  };

  const handleOAuthConnect = async (platName) => {
    const res = await marketingAPI.getOAuthUrl(platName);
    if (res?.oauth_url) {
      window.open(res.oauth_url, '_blank', 'width=600,height=700');
      showToast(`تم فتح توثيق OAuth لمنصة ${platName}`);
    } else {
      showToast(res?.message || `تكامل OAuth لمنصة ${platName} قيد التهيئة؛ استخدم التفعيل اليدوي`);
    }
  };

  const handleTriggerSync = async () => {
    setLoading(true);
    try {
      const res = await marketingAPI.triggerSync();
      if (res?.success) { showToast(res.message || 'تمت المزامنة'); fetchAllMarketingData(); }
      else showToast(res?.error || 'فشل المزامنة', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleApproveRec = async (recId) => {
    const res = await marketingAPI.approveRecommendation(recId);
    if (res?.success) { showToast(res.message || 'تم اعتماد التوصية'); fetchAllMarketingData(); }
    else showToast(res?.error || 'تعذر تأكيد الموافقة', 'error');
  };

  const handleSaveWeights = async () => {
    const res = await marketingAPI.updateWeights(weightsMap);
    if (res?.success) { showToast(res.message || 'تم حفظ الأوزان بنجاح'); fetchAllMarketingData(); }
    else showToast(res?.error || 'فشل حفظ الأوزان', 'error');
  };

  const handleSendAIChat = async (queryText) => {
    const q = queryText || chatInput;
    if (!q.trim()) return;
    setChatMessages((prev) => [...prev, { sender: 'user', text: q.trim() }]);
    if (!queryText) setChatInput('');
    setChatLoading(true);
    try {
      const res = await marketingAPI.askAIChat(q.trim());
      if (res?.success) setChatMessages((prev) => [...prev, { sender: 'ai', text: res.answer, source: res.data_source }]);
      else showToast(res?.error || 'خطأ في إجابة الذكاء الاصطناعي', 'error');
    } finally {
      setChatLoading(false);
    }
  };

  return {
    campaignName, setCampaignName, platform, setPlatform,
    modelName, setModelName, paymentAccount, setPaymentAccount,
    objective, setObjective, budget, setBudget,
    actualSpend, setActualSpend, status, setStatus, startDate, setStartDate,
    weightsMap, setWeightsMap, chatInput, setChatInput, chatMessages, chatLoading,
    handleSubmitCampaign, handleUpdateCampaign, handleSaveContent,
    handleTogglePlatform, handleSavePlatformAccount, handleAddPlatform,
    handleOAuthConnect, handleTriggerSync, handleApproveRec, handleSaveWeights, handleSendAIChat,
  };
}

export default useMarketingActions;
