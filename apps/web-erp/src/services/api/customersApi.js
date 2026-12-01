/**
 * ============================================================================
 * customersApi.js — CRM Customer Records & Measurements Network Service
 * Domain: CRM & Customer Success | Architecture Standard: Rule 1, 3 & 4
 * ============================================================================
 */
export const customerAPI = {
    getCustomers: async (params = {}) => {
      try {
        const query = new URLSearchParams(params).toString();
        const url = query ? `/api/crm/customers?${query}` : '/api/crm/customers';
        const res = await fetch(url).then(r => r.json());
        if (res && res.success && Array.isArray(res.data)) return res.data;
      } catch (e) {}
      const gasRes = await Promise.resolve({ success: false });
      return gasRes && Array.isArray(gasRes.data) ? gasRes.data : [];
    },
    getCustomerById: async (id) => {
      try {
        const res = await fetch(`/api/crm/customers?search=${encodeURIComponent(id)}`).then(r => r.json());
        if (res && res.success && Array.isArray(res.data) && res.data.length > 0) return res.data[0];
      } catch (e) {}
      return await Promise.resolve({ success: false });
    },
    createCustomer: async (data) => {
      try {
        const res = await fetch('/api/crm/customers', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data)
        }).then(r => r.json());
        if (res && res.success) return res;
        if (res && res.error) throw new Error(res.error);
      } catch (e) {
        if (e.message && e.message.includes('مسجل مسبقاً')) throw e;
      }
      return await Promise.resolve({ success: false });
    },
    saveCustomer: async (data) => {
      return await customerAPI.createCustomer(data);
    },
    updateCustomer: async (id, data) => {
      return await customerAPI.createCustomer({ customer_id: id, ...data });
    },
    deleteCustomer: async (id) => {
      return await Promise.resolve({ success: false });
    },
    getMeasurements: async (customerId) => {
      try {
        const cust = await customerAPI.getCustomerById(customerId);
        return cust?.measurements || [];
      } catch (e) {
        return [];
      }
    }
  };

export default customerAPI;
