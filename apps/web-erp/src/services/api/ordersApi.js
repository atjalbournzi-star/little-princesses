
/**
 * ============================================================================
 * ordersApi.js — Sales Orders, Order Lifecycle & Payments Network Service
 * Domain: Sales & Point of Sale | Architecture Standard: Rule 1, 3 & 4
 * ============================================================================
 */
export const salesAPI = {
    getOrders: async () => {
      try {
        const res = await fetch('/api/sales/orders').then(r => r.json());
        if (res && res.success && Array.isArray(res.data)) return res;
      } catch (e) {}
      const gasRes = await Promise.resolve({ success: false });
      return { success: true, data: gasRes && Array.isArray(gasRes.data) ? gasRes.data : [], kpis: {} };
    },
    createOrder: async (data) => {
      try {
        const res = await fetch('/api/sales/orders', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data)
        }).then(r => r.json());
        if (res && res.success) return res;
        if (res && res.error) throw new Error(res.error);
      } catch (e) {
        if (e.message) throw e;
      }
      return await Promise.resolve({ success: false });
    },
    updateOrder: async (id, data) => {
      const resp = await fetch('/api/sales/orders/update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, ...data })
      });
      const res = await resp.json().catch(() => ({}));
      if (resp.ok && res && res.success) return res;
      const err = new Error(resp.extractedError || res?.error || res?.message || `فشل تحديث الطلب (${resp.status})`);
      err.status = resp.status;
      throw err;
    },
    deleteOrder: async (id) => {
      const resp = await fetch('/api/sales/orders/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id })
      });
      const res = await resp.json().catch(() => ({}));
      if (resp.ok && res && res.success) return res;
      const err = new Error(resp.extractedError || res?.error || res?.message || `تعذر إلغاء الطلب (${resp.status})`);
      err.status = resp.status;
      throw err;
    },
    returnPosOrder: async (orderId, payload = {}) => {
      const res = await fetch(`/api/pos/orders/${encodeURIComponent(orderId)}/return`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok || !json.success) {
        throw new Error(json.error || json.message || 'تعذر تنفيذ مرتجع المبيعات');
      }
      return json;
    }
  };

  export const orderAPI = {
    getOrders: async () => {
      try {
        const res = await fetch('/api/sales/orders').then(r => r.json());
        if (res && res.success && Array.isArray(res.data)) return res.data;
      } catch (e) {}
      const gasRes = await Promise.resolve({ success: false });
      return gasRes && Array.isArray(gasRes.data) ? gasRes.data : [];
    },
    getOrderById: async (id) => {
      return await Promise.resolve({ success: false });
    },
    createOrder: async (data) => {
      return await salesAPI.createOrder(data);
    },
    updateOrder: async (id, data) => {
      return await salesAPI.updateOrder(id, data);
    },
    deleteOrder: async (id) => {
      return await salesAPI.deleteOrder(id);
    }
  };

  export const paymentAPI = {
    getPayments: async () => {
      const gasRes = await Promise.resolve({ success: false });
      return gasRes && Array.isArray(gasRes.data) ? gasRes.data : [];
    },
    createPayment: async (data) => {
      return await Promise.resolve({ success: false });
    }
  };
