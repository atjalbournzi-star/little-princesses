import React, { useState } from 'react';
import { InventoryFilterBar } from './inventory/components/InventoryFilterBar.jsx';
import { InventoryHeader } from './inventory/components/InventoryHeader.jsx';
import { InventoryModals } from './inventory/components/InventoryModals.jsx';
import { InventoryMovementsTable } from './inventory/components/InventoryMovementsTable.jsx';
import { InventoryPurchasesTable } from './inventory/components/InventoryPurchasesTable.jsx';
import { InventoryTable } from './inventory/components/InventoryTable.jsx';
import { useInventoryActions } from './inventory/hooks/useInventoryActions.js';
import { useInventoryData } from './inventory/hooks/useInventoryData.js';
import { inventoryUtils } from './inventory/utils/inventoryUtils.js';

// src/features/Inventory.jsx
// المنسق العام والمعماري لوحدة إدارة المخزون والمستودعات والتوريدات (Layout Orchestrator)
export function Inventory({ inventory = [], setInventory, purchases = [], orders = [], showToast, currency }) {
  const [isManageWarehouseOpen, setIsManageWarehouseOpen] = useState(false);
  const [whRefreshKey, setWhRefreshKey] = useState(0);
  const [isAddReadyModalOpen, setIsAddReadyModalOpen] = useState(false);
  const [isOpsHubOpen, setIsOpsHubOpen] = useState(false);
  const [hangtagTargetItem, setHangtagTargetItem] = useState(null);

  const data = useInventoryData({ inventory, setInventory, purchases, showToast, currency });
  const actions = useInventoryActions({
    inventory,
    setInventory,
    showToast,
    refreshInventory: data.refreshInventory,
    fetchTransactions: data.fetchTransactions,
    currency,
  });

  const handleOpenOpsHub = () => {
    setIsOpsHubOpen(true);
    if ((inventory || []).length > 0) actions.openTransferModal(null);
  };

  const handleCloseOpsHub = () => {
    setIsOpsHubOpen(false);
    actions.setTransferringItem(null);
    actions.setAdjustingItem(null);
  };

  return (
    <div className="space-y-2 animate-fadeIn text-right" dir="rtl">
      {/* 1. ترويسة المخزون وشبكة المحاور الأربعة وشريط المؤشرات العليا */}
      <InventoryHeader
        stats={data.stats}
        onOpenAdd={() => actions.setIsAddModalOpen(true)}
        onOpenAddReadyProduct={() => setIsAddReadyModalOpen(true)}
        onOpenManageWarehouses={() => setIsManageWarehouseOpen(true)}
        onOpenOpsHub={handleOpenOpsHub}
        activeTab={data.activeTab}
        setActiveTab={data.setActiveTab}
        stockAlertFilter={data.stockAlertFilter}
        setStockAlertFilter={data.setStockAlertFilter}
      />

      {/* 2. حاوية الفلاتر والجدول */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden p-3 space-y-2.5 shadow-xs">
        <InventoryFilterBar
          activeTab={data.activeTab}
          setActiveTab={data.setActiveTab}
          search={data.search}
          setSearch={data.setSearch}
          categoryFilter={data.categoryFilter}
          setCategoryFilter={data.setCategoryFilter}
          warehouseFilter={data.warehouseFilter}
          setWarehouseFilter={data.setWarehouseFilter}
          stockAlertFilter={data.stockAlertFilter}
          setStockAlertFilter={data.setStockAlertFilter}
          onRefresh={data.refreshInventory}
          isRefreshing={data.isRefreshing}
          counts={{
            fabricsCount: (inventory || []).filter((i) => !(inventoryUtils?.isReadyDressItem?.(i))).length,
            readyDressesCount: (inventory || []).filter((i) => inventoryUtils?.isReadyDressItem?.(i)).length,
            purchasesCount: (purchases || []).length,
            txnsCount: (data.transactions || []).length,
          }}
        />

        {/* 3. استعراض التبويب النشط */}
        {(data.activeTab === 'stock' || data.activeTab === 'ready_dresses') && (
          <InventoryTable
            items={data.filteredInventory}
            activeCurrDef={data.activeCurrDef}
            isBaseCurrency={data.isBaseCurrency}
            activeTargetCurr={data.activeTargetCurr}
            onOpenAdjust={actions.openAdjustModal}
            onOpenTransfer={actions.openTransferModal}
            onOpenMovements={actions.setSelectedItemForMovements}
            onOpenHangtag={(item) => setHangtagTargetItem(item)}
          />
        )}
        {data.activeTab === 'purchases' && (
          <InventoryPurchasesTable purchases={data.filteredPurchases} currencyDisplay={data.currencyDisplay} />
        )}
        {data.activeTab === 'movements' && (
          <InventoryMovementsTable transactions={data.filteredTransactions} />
        )}
      </div>

      {/* 4. النوافذ المنبثقة التفاعلية */}
      <InventoryModals
        inventory={inventory}
        currency={currency}
        data={data}
        actions={actions}
        showToast={showToast}
        isManageWarehouseOpen={isManageWarehouseOpen}
        setIsManageWarehouseOpen={setIsManageWarehouseOpen}
        whRefreshKey={whRefreshKey}
        setWhRefreshKey={setWhRefreshKey}
        isAddReadyModalOpen={isAddReadyModalOpen}
        setIsAddReadyModalOpen={setIsAddReadyModalOpen}
        isOpsHubOpen={isOpsHubOpen}
        onCloseOpsHub={handleCloseOpsHub}
        hangtagTargetItem={hangtagTargetItem}
        setHangtagTargetItem={setHangtagTargetItem}
      />
    </div>
  );
}

if (typeof module !== 'undefined' && module.exports) module.exports = Inventory;
export default Inventory;
