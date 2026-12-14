import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState, useEffect, useCallback } from 'react';
import { BrandService } from '../../../services/brandService.js';

// src/features/dashboard/hooks/useDashboardActions.js
// خطاف إدارة إجراءات وأحداث لوحة التحكم والرادار الذكي والتنقل السريع
export function useDashboardActions({ setActiveTab } = {}) {
  const [timeHorizon, setTimeHorizon] = useState('all');
  const [trendMode, setTrendMode] = useState('daily');
  const [hoveredPoint, setHoveredPoint] = useState(null);
  const [watchdogData, setWatchdogData] = useState(null);

  // جلب بيانات رادار المشغل ومشاركتها مع الهيدر لتفادي الطلب المكرر
  useEffect(() => {
    let isMounted = true;
    const handleWatchdogEvent = (e) => {
      if (isMounted && e?.detail) setWatchdogData(e.detail);
    };
    const fetchWatchdog = async () => {
      try {
        const res = await apiFetch('/api/atelier/watchdog', { silent: true, timeoutMs: 35000 });
        if (res.ok) {
          const data = await res.json();
          if (data && data.success && isMounted) {
            setWatchdogData(data.data);
          }
        }
      } catch (e) {}
    };

    window.addEventListener('lp:watchdogData', handleWatchdogEvent);
    const t = setTimeout(fetchWatchdog, 60);
    const handleRefresh = () => fetchWatchdog();
    window.addEventListener('erp:ordersChanged', handleRefresh);
    window.addEventListener('erp:alterationChanged', handleRefresh);

    return () => {
      isMounted = false;
      clearTimeout(t);
      window.removeEventListener('lp:watchdogData', handleWatchdogEvent);
      window.removeEventListener('erp:ordersChanged', handleRefresh);
      window.removeEventListener('erp:alterationChanged', handleRefresh);
    };
  }, []);

  // إرسال تذكير واتساب لمواعيد البروفة والتسليم
  const handleSendWhatsApp = useCallback((phone, orderNo) => {
    if (!phone) return;
    const cleanPhone = String(phone).replace(/[^0-9]/g, '');
    const brandName = (typeof window !== 'undefined' && BrandService) ? BrandService.getProfile().name : 'نظام الإدارة المتكامل';
    const msg = `أهلاً بكِ في ${brandName} 👑\nنود تذكيركِ بموعد تسليم/بروفة فستانكِ الراقي (طلب #${orderNo || ''}) اليوم. يسعدنا تشريفكِ!`;
    const url = `https://wa.me/${cleanPhone}?text=${encodeURIComponent(msg)}`;
    window.open(url, '_blank', 'noopener,noreferrer');
  }, []);

  // التنقل السريع للأقسام
  const navigateTo = useCallback((tabName) => {
    if (typeof setActiveTab === 'function') {
      setActiveTab(tabName);
    }
  }, [setActiveTab]);

  return {
    timeHorizon,
    setTimeHorizon,
    trendMode,
    setTrendMode,
    hoveredPoint,
    setHoveredPoint,
    watchdogData,
    handleSendWhatsApp,
    navigateTo
  };
}

export default useDashboardActions;
