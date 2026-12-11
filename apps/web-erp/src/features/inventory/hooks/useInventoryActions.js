import { apiFetch } from '../../../services/api/apiClient.js';
import React, { useState } from 'react';
import { inventoryUtils } from '../utils/inventoryUtils.js';
import { inventoryAPI } from '../../../services/api/inventoryApi.js';
import { getLocalTodayIso } from '../../../config/constants.js';
// src/features/inventory/hooks/useInventoryActions.js
// خطاف عمليات المخزون: الإضافة، تسويات الجرد، المناقلات، والحوكمة
export function useInventoryActions({ inventory = [], setInventory, showToast, refreshInventory, fetchTransactions, currency }) {
  const u = inventoryUtils || {};
  const getItemName = u.getItemName || (i => i?.item_name || i?.name || '');
  const getItemQty = u.getItemQty || (i => parseFloat(i?.qty || i?.quantity || 0) || 0);
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [formData, setFormData] = useState(() => u.getInitialInventoryForm ? u.getInitialInventoryForm(currency) : {
    item_name: '', category: 'أقمشة', qty: '', cost: '', total_value: '',
    currency: currency?.code || 'YER', supply_date: getLocalTodayIso(), location: '', warehouse_id: '', reorder_level: 5
  });
  const [adjustingItem, setAdjustingItem] = useState(null);
  const [adjustType, setAdjustType] = useState('wastage');
  const [adjustWarehouseId, setAdjustWarehouseId] = useState('');
  const [adjustQty, setAdjustQty] = useState('');
  const [adjustReason, setAdjustReason] = useState('');
  const [isSubmittingAdjust, setIsSubmittingAdjust] = useState(false);
  const [transferringItem, setTransferringItem] = useState(null);
  const [transferFrom, setTransferFrom] = useState('');
  const [transferTo, setTransferTo] = useState('');
  const [transferQty, setTransferQty] = useState('');
  const [transferNotes, setTransferNotes] = useState('');
  const [isSubmittingTransfer, setIsSubmittingTransfer] = useState(false);

  const [selectedItemForMovements, setSelectedItemForMovements] = useState(null);
  const [isAddWarehouseOpen, setIsAddWarehouseOpen] = useState(false);

  const handleQtyChange = (e) => {
    const q = e.target.value;
    const c = formData.cost;
    const t = (c !== '' && !isNaN(parseFloat(c))) ? (parseFloat(q || 0) * parseFloat(c)).toFixed(2) : formData.total_value;
    setFormData(prev => ({ ...prev, qty: q, total_value: t }));
  };

  const handleCostChange = (e) => {
    const c = e.target.value;
    const q = formData.qty;
    const t = (q !== '' && !isNaN(parseFloat(q))) ? (parseFloat(q) * parseFloat(c || 0)).toFixed(2) : formData.total_value;
    setFormData(prev => ({ ...prev, cost: c, total_value: t }));
  };

  const handleTotalChange = (e) => {
    const t = e.target.value;
    const q = formData.qty;
    const c = (q !== '' && parseFloat(q) > 0) ? (parseFloat(t || 0) / parseFloat(q)).toFixed(4) : formData.cost;
    setFormData(prev => ({ ...prev, total_value: t, cost: c }));
  };

  const openAdjustModal = async (item, type = 'wastage') => {
    let whs = Array.isArray(u.WAREHOUSES) ? u.WAREHOUSES : [];
    if (whs.length === 0 && u.refreshWarehouses) whs = await u.refreshWarehouses();
    const defWh = item?.warehouse_details?.[0]?.warehouse_id || item?.warehouse_id || whs[0]?.id || whs[0]?.code || '';
    setAdjustingItem(item); setAdjustType(type); setAdjustWarehouseId(defWh); setAdjustQty(''); setAdjustReason('');
  };

  const applyTransferSelection = (targetItem, whList) => {
    const res = u.resolveTransferDefaults
      ? u.resolveTransferDefaults(targetItem, inventory, whList)
      : { item: targetItem || (inventory || [])[0] || null, fromId: whList[0]?.id || '', toId: whList[1]?.id || '' };
    if (!res.item) return false;
    setTransferringItem(res.item);
    setTransferFrom(res.fromId);
    setTransferTo(res.toId);
    setTransferQty('');
    return true;
  };

  const openTransferModal = async (item = null) => {
    let whs = Array.isArray(u.WAREHOUSES) ? u.WAREHOUSES : [];
    if (whs.length === 0 && u.refreshWarehouses) whs = await u.refreshWarehouses();
    if (!applyTransferSelection(item, whs)) {
      return showToast?.('لا توجد أصناف مسجلة في المخزون للمناقلة ⚠️', 'error');
    }
    setTransferNotes('');
  };

  const handleSelectTransferItem = (itemId) => {
    const found = (inventory || []).find(i => String(i.id) === String(itemId));
    if (found) applyTransferSelection(found, Array.isArray(u.WAREHOUSES) ? u.WAREHOUSES : []);
  };

  const handleTransferFromChange = (newFromId) => {
    setTransferFrom(newFromId);
    if (newFromId === transferTo) {
      const whs = Array.isArray(u.WAREHOUSES) ? u.WAREHOUSES : [];
      const alt = whs.find(w => (w.id || w.code) !== newFromId);
      setTransferTo(alt ? (alt.id || alt.code) : '');
    }
  };

  const handleAddItem = async (e) => {
    e.preventDefault();
    if (!formData.item_name) return showToast?.('اسم الصنف مطلوب ⚠️', 'error');

    const costVal = parseFloat(formData.cost) || 0;
    const qtyVal = parseFloat(formData.qty) || 0;
    const newItem = {
      id: Date.now(), ...formData, item_code: `MAT-${Math.floor(100 + Math.random() * 900)}`,
      cost_per_unit: costVal, unit_cost: costVal, cost_per_meter: costVal,
      total_value: parseFloat(formData.total_value) || (costVal * qtyVal),
      location: formData.location || '', warehouse_id: formData.warehouse_id || '',
      available_qty: qtyVal, quantity_meters: qtyVal, quantity: qtyVal, qty: qtyVal, reorder_level: parseFloat(formData.reorder_level) || 5
    };

    try {
      if (inventoryAPI?.createItem) {
        const res = await inventoryAPI.createItem(newItem);
        if (res?.success) {
          const saved = { ...newItem, id: res.id || newItem.id };
          setInventory?.(prev => [saved, ...(prev || []).filter(i => i.id !== saved.id)]);
          showToast?.(res.message || 'تمت إضافة الصنف للمخزون بنجاح 📦');
          setIsAddModalOpen(false);
          return;
        }
      }
      setInventory?.(prev => [newItem, ...(prev || [])]);
      showToast?.('تمت إضافة الصنف للمخزون بنجاح 📦');
    } catch (err) {
      setInventory?.(prev => [newItem, ...(prev || [])]);
      showToast?.(err.message || 'تم الحفظ محلياً ⚡');
    } finally {
      setIsAddModalOpen(false);
      if (u.getInitialInventoryForm) setFormData(u.getInitialInventoryForm(currency));
    }
  };

  const handleExecuteAdjust = async (e) => {
    e.preventDefault();
    if (!adjustingItem) return;
    if (!adjustWarehouseId) return showToast?.('يجب تحديد المستودع المستهدف للتسوية ⚠️', 'error');
    const vQty = parseFloat(adjustQty);
    if (!vQty || vQty <= 0) return showToast?.('الكمية المراد تسويتها يجب أن تكون أكبر من الصفر ⚠️', 'error');
    const whAvail = u.getItemWarehouseStock ? u.getItemWarehouseStock(adjustingItem, adjustWarehouseId) : getItemQty(adjustingItem);
    if (adjustType === 'wastage' && vQty > whAvail) return showToast?.(`الكمية المطلوبة (${vQty}) تتجاوز المتاح في المستودع (${whAvail}) ⚠️`, 'error');
    setIsSubmittingAdjust(true);
    try {
      if (inventoryAPI?.adjustInventory) {
        const res = await inventoryAPI.adjustInventory({
          item_id: adjustingItem.id, item_name: getItemName(adjustingItem), warehouse_id: adjustWarehouseId,
          adj_type: adjustType, variance_qty: vQty,
          reason: adjustReason || (adjustType === 'wastage' ? 'إهلاك تالف وهالك أقمشة' : 'تسوية فائض جردي')
        });
        const payloadRes = res?.data || res;
        if (res?.success) {
          showToast?.(payloadRes?.message || res.message || 'تم ترحيل قيد التسوية الجردية بنجاح ⚖️');
          await refreshInventory?.(false);
          fetchTransactions?.();
          setAdjustingItem(null); setAdjustWarehouseId(''); setAdjustQty(''); setAdjustReason('');
        } else showToast?.(res?.error || res?.message || 'فشلت عملية التسوية', 'error');
      }
    } catch (err) { showToast?.(err.message || 'خطأ أثناء تنفيذ التسوية', 'error'); }
    finally { setIsSubmittingAdjust(false); }
  };

  const handleExecuteTransfer = async (e) => {
    e.preventDefault();
    if (!transferringItem) return;
    if (!transferFrom || !transferTo) return showToast?.('يجب تحديد مستودع المصدر ومستودع الوجهة ⚠️', 'error');
    if (transferFrom === transferTo) return showToast?.('لا يمكن التحويل لنفس المستودع ⚠️', 'error');
    const tQty = parseFloat(transferQty);
    const srcAvail = u.getItemWarehouseStock ? u.getItemWarehouseStock(transferringItem, transferFrom) : getItemQty(transferringItem);
    if (!tQty || tQty <= 0) return showToast?.('الكمية يجب أن تكون أكبر من الصفر ⚠️', 'error');
    if (tQty > srcAvail) return showToast?.(`الكمية تتجاوز الرصيد المتاح في مستودع المصدر (${srcAvail}) ⚠️`, 'error');

    setIsSubmittingTransfer(true);
    try {
      const fromName = u.getWarehouseName ? u.getWarehouseName(transferFrom) : transferFrom;
      const toName = u.getWarehouseName ? u.getWarehouseName(transferTo) : transferTo;
      const res = await apiFetch('/api/inventory/transfer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          inventory_id: transferringItem.id, item_id: transferringItem.id,
          item_name: getItemName(transferringItem), quantity: tQty,
          from_warehouse_id: transferFrom, to_warehouse_id: transferTo,
          from_warehouse: transferFrom, to_warehouse: transferTo,
          notes: transferNotes || `مناقلة من ${fromName} إلى ${toName}`
        })
      }).then(r => r.json());
      if (res?.success) {
        const trfNum = res.transfer_ref ? ` (${res.transfer_ref})` : '';
        const jvNum = res.journal_entry_no ? ` [قيد: ${res.journal_entry_no}]` : '';
        showToast?.(res.message || `تمت مناقلة ${tQty} بنجاح 🔄${trfNum}${jvNum}`);
        await refreshInventory?.(false);
        fetchTransactions?.();
        setTransferringItem(null); setTransferQty(''); setTransferNotes('');
      } else showToast?.(res?.error || res?.message || 'فشلت عملية المناقلة', 'error');
    } catch (err) {
      showToast?.(err.message || 'خطأ أثناء تنفيذ المناقلة', 'error');
    } finally { setIsSubmittingTransfer(false); }
  };

  const handleReconcileGovernance = async () => {
    try {
      const res = await apiFetch('/api/inventory/reconcile', { method: 'POST' }).then(r => r.json());
      if (res?.success) { await refreshInventory?.(false); fetchTransactions?.(); showToast?.(res.message || 'تمت تسوية ومطابقة أرصدة المخزون ⚖️✨'); }
      else showToast?.(res?.error || 'فشلت تسوية المخزون', 'error');
    } catch (e) { showToast?.('خطأ أثناء مطابقة المخزون ⚠️', 'error'); }
  };

  return {
    isAddModalOpen, setIsAddModalOpen, formData, setFormData, handleQtyChange, handleCostChange, handleTotalChange, handleAddItem,
    adjustingItem, setAdjustingItem, adjustType, setAdjustType, adjustWarehouseId, setAdjustWarehouseId, adjustQty, setAdjustQty,
    adjustReason, setAdjustReason, isSubmittingAdjust, handleExecuteAdjust, openAdjustModal,
    transferringItem, setTransferringItem, transferFrom, setTransferFrom: handleTransferFromChange, transferTo, setTransferTo,
    transferQty, setTransferQty, transferNotes, setTransferNotes, isSubmittingTransfer, handleExecuteTransfer, openTransferModal,
    handleSelectTransferItem, selectedItemForMovements, setSelectedItemForMovements, isAddWarehouseOpen, setIsAddWarehouseOpen,
    handleReconcileGovernance
  };
}

if (typeof module !== 'undefined' && module.exports) module.exports = useInventoryActions;

export default useInventoryActions;
