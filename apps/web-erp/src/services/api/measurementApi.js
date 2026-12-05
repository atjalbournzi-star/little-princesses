// measurementApi.js — A4 Homography Measurement Studio Client Service (ES Module)

export const measurementApi = {
  async saveStudioSession(payload) {
    try {
      const res = await fetch('/api/v1/studio/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const json = await res.json();
      if (res.ok && json?.success) return json;
      return { success: false, status: res.status, locked: res.status === 409 || Boolean(json?.locked), error: json?.error || 'تعذر حفظ جلسة المعايرة' };
    } catch (err) {
      return { success: false, error: err.message };
    }
  },

  async fetchSessionByOrderId(orderId) {
    if (!orderId || !orderId.trim()) return { success: false, error: 'رقم الطلب مطلوب للبحث' };
    const cleanId = encodeURIComponent(orderId.trim());
    try {
      const res = await fetch(`/api/v1/studio/${cleanId}`);
      const json = await res.json();
      if (res.ok && json?.success) return json;
      return json || { success: false, error: 'لم يتم العثور على الجلسة' };
    } catch (err) {
      return { success: false, error: err.message };
    }
  },

  async fetchRecentSessions(limit = 20) {
    try {
      const res = await fetch(`/api/v1/studio/recent?limit=${limit || 20}`);
      const json = await res.json();
      if (res.ok && json?.success) return json;
      return { success: false, data: [] };
    } catch (err) {
      return { success: false, data: [] };
    }
  },

  async approveStudioSession(target) {
    const payload = typeof target === 'string' ? { order_id: target, status: 'approved' } : target;
    try {
      const res = await fetch('/api/v1/studio/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const json = await res.json();
      if (res.ok && json?.success) return json;
      return {
        success: false, status: res.status, sync_pending: Boolean(json?.sync_pending),
        data: json?.data || null, erp_sync: json?.erp_sync || null,
        error: json?.error || json?.message || 'تعذر اعتماد الجلسة',
      };
    } catch (err) {
      return { success: false, error: err.message };
    }
  },

  async detectA4Subpixel(imageBase64) {
    try {
      const res = await fetch('/api/v1/studio/detect-a4-subpixel', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageBase64 }),
      });
      return await res.json();
    } catch (err) {
      return { success: false, error: err.message };
    }
  },
};

export default measurementApi;
