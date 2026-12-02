import React from 'react';
import { AddReadyProductModal } from './inventory/components/AddReadyProductModal.jsx';
import { InventoryAddItemModal } from './inventory/components/InventoryAddItemModal.jsx';
import { InventoryFilterBar } from './inventory/components/InventoryFilterBar.jsx';
import { InventoryHeader } from './inventory/components/InventoryHeader.jsx';
import { InventoryMovementsTable } from './inventory/components/InventoryMovementsTable.jsx';
import { InventoryPurchasesTable } from './inventory/components/InventoryPurchasesTable.jsx';
import { InventoryTable } from './inventory/components/InventoryTable.jsx';
import { ItemMovementModal } from './inventory/components/ItemMovementModal.jsx';
import { StockAdjustmentModal } from './inventory/components/StockAdjustmentModal.jsx';
import { WarehouseAddModal } from './inventory/components/WarehouseAddModal.jsx';
import { WarehouseManageModal } from './inventory/components/WarehouseManageModal.jsx';
import { WarehouseTransferModal } from './inventory/components/WarehouseTransferModal.jsx';
import { useInventoryActions } from './inventory/hooks/useInventoryActions.js';
import { useInventoryData } from './inventory/hooks/useInventoryData.js';
import { inventoryUtils } from './inventory/utils/inventoryUtils.js';
import { HangtagPrintModal } from './orders/components/HangtagPrintModal.jsx';
import { CurrencyService } from '../services/currencyService.js';
// src/features/Inventory.jsx
// المنسق العام والمعماري لوحدة إدارة المخزون والمستودعات والتوريدات (Layout Orchestrator)
export function Inventory({ inventory = [], setInventory, purchases = [], orders = [], showToast, currency }) {
  const activeDef = CurrencyService.getActiveCurrencyDef(currency);
  // استدعاء الخطافات المعيارية مع بدائل آمنة ضد الانهيار
  const useData = useInventoryData || (() => ({
    activeTab: 'stock', setActiveTab: () => {}, search: '', setSearch: () => {},
    categoryFilter: 'الكل', setCategoryFilter: () => {}, warehouseFilter: 'الكل', setWarehouseFilter: () => {},
    stockAlertFilter: 'all', setStockAlertFilter: () => {}, isRefreshing: false, refreshInventory: () => {},
    transactions: [], filteredInventory: inventory, filteredPurchases: purchases, filteredTransactions: [],
    stats: {}, currencyDisplay: `${activeDef.code} ${activeDef.symbol}`.trim(), activeCurrDef: activeDef,
    isBaseCurrency: activeDef.code === CurrencyService.BASE_CURRENCY, activeTargetCurr: activeDef.code
  }));
  const useActions = useInventoryActions || (() => ({
    isAddModalOpen: false, setIsAddModalOpen: () => {}, formData: {}, setFormData: () => {},
    handleQtyChange: () => {}, handleCostChange: () => {}, handleTotalChange: () => {}, handleAddItem: () => {},
    adjustingItem: null, setAdjustingItem: () => {}, adjustType: 'wastage', setAdjustType: () => {},
    adjustWarehouseId: '', setAdjustWarehouseId: () => {},
    adjustQty: '', setAdjustQty: () => {}, adjustReason: '', setAdjustReason: () => {},
    isSubmittingAdjust: false, handleExecuteAdjust: () => {}, openAdjustModal: () => {},
    transferringItem: null, setTransferringItem: () => {}, transferFrom: '', setTransferFrom: () => {},
    transferTo: '', setTransferTo: () => {}, transferQty: '', setTransferQty: () => {},
    transferNotes: '', setTransferNotes: () => {}, isSubmittingTransfer: false, handleExecuteTransfer: () => {},
    openTransferModal: () => {}, selectedItemForMovements: null, setSelectedItemForMovements: () => {},
    isAddWarehouseOpen: false, setIsAddWarehouseOpen: () => {},
    handleReconcileGovernance: () => {}
  }));
  // استدعاء المكونات المعيارية من window مع حماية Fallbacks
  const HeaderComp = InventoryHeader || null;
  const FilterBarComp = InventoryFilterBar || null;
  const TableComp = InventoryTable || null;
  const PurchasesTableComp = InventoryPurchasesTable || null;
  const MovementsTableComp = InventoryMovementsTable || null;
  const AddItemModalComp = InventoryAddItemModal || null;
  const StockAdjustmentModalComp = StockAdjustmentModal || null;
  const WarehouseTransferModalComp = WarehouseTransferModal || null;
  const ItemMovementModalComp = ItemMovementModal || null;
  const WarehouseAddModalComp = WarehouseAddModal || null;
  const WarehouseManageModalComp = WarehouseManageModal || null;
  const AddReadyProductModalComp = AddReadyProductModal || null;
  const HangtagModalComp = HangtagPrintModal || null;
  const ReactRef = window.React || React;
  const [isManageWarehouseOpen, setIsManageWarehouseOpen] = ReactRef.useState(false);
  const [isAddReadyModalOpen, setIsAddReadyModalOpen] = ReactRef.useState(false);
  const [hangtagTargetItem, setHangtagTargetItem] = ReactRef.useState(null);
  const data = useData({ inventory, setInventory, purchases, showToast, currency });
  const actions = useActions({
    inventory, setInventory, showToast,
    refreshInventory: data.refreshInventory, fetchTransactions: data.fetchTransactions, currency
  });
  return (
    <div className="space-y-1 animate-fadeIn text-right" dir="rtl">
      {/* 1. ترويسة المخزون وبطاقات المؤشرات العليا المدمجة */}
      {HeaderComp && (
        <HeaderComp
          stats={data.stats}
          onOpenAdd={() => actions.setIsAddModalOpen(true)}
          onOpenAddReadyProduct={() => setIsAddReadyModalOpen(true)}
          onReconcile={actions.handleReconcileGovernance}
          onOpenTransfer={() => actions.openTransferModal(null)}
          onOpenAddWarehouse={() => actions.setIsAddWarehouseOpen(true)}
          onOpenManageWarehouses={() => setIsManageWarehouseOpen(true)}
        />
      )}
      {/* 2. حاوية الفلاتر والجدول المتطابقة مع الهوية البصرية لشاشة السندات */}
      <div className="bg-white dark:bg-[#111C38] rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden p-2 space-y-1.5">
        {FilterBarComp && (
          <FilterBarComp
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
              fabricsCount: (inventory || []).filter(i => !(inventoryUtils?.isReadyDressItem?.(i))).length,
              readyDressesCount: (inventory || []).filter(i => inventoryUtils?.isReadyDressItem?.(i)).length,
              purchasesCount: (purchases || []).length,
              txnsCount: (data.transactions || []).length
            }}
          />
        )}
        {/* 3. استعراض التبويب النشط */}
        {(data.activeTab === 'stock' || data.activeTab === 'ready_dresses') && TableComp && (
          <TableComp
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
        {data.activeTab === 'purchases' && PurchasesTableComp && (
          <PurchasesTableComp purchases={data.filteredPurchases} currencyDisplay={data.currencyDisplay} />
        )}
        {data.activeTab === 'movements' && MovementsTableComp && (
          <MovementsTableComp transactions={data.filteredTransactions} />
        )}
      </div>
      {/* 4. النوافذ المنبثقة التفاعلية */}
      {AddItemModalComp && (
        <AddItemModalComp
          isOpen={actions.isAddModalOpen}
          onClose={() => actions.setIsAddModalOpen(false)}
          formData={actions.formData}
          setFormData={actions.setFormData}
          handleQtyChange={actions.handleQtyChange}
          handleCostChange={actions.handleCostChange}
          handleTotalChange={actions.handleTotalChange}
          onSubmit={actions.handleAddItem}
          currency={currency}
        />
      )}
      {StockAdjustmentModalComp && (
        <StockAdjustmentModalComp
          adjustingItem={actions.adjustingItem} setAdjustingItem={actions.setAdjustingItem}
          adjustType={actions.adjustType} setAdjustType={actions.setAdjustType}
          adjustWarehouseId={actions.adjustWarehouseId} setAdjustWarehouseId={actions.setAdjustWarehouseId}
          adjustQty={actions.adjustQty} setAdjustQty={actions.setAdjustQty}
          adjustReason={actions.adjustReason} setAdjustReason={actions.setAdjustReason}
          isSubmittingAdjust={actions.isSubmittingAdjust} onSubmit={actions.handleExecuteAdjust}
          currencyDisplay={data.currencyDisplay}
        />
      )}
      {WarehouseTransferModalComp && (
        <WarehouseTransferModalComp
          inventory={inventory}
          transferringItem={actions.transferringItem} setTransferringItem={actions.setTransferringItem}
          onSelectTransferItem={actions.handleSelectTransferItem}
          transferFrom={actions.transferFrom} setTransferFrom={actions.setTransferFrom}
          transferTo={actions.transferTo} setTransferTo={actions.setTransferTo}
          transferQty={actions.transferQty} setTransferQty={actions.setTransferQty}
          transferNotes={actions.transferNotes} setTransferNotes={actions.setTransferNotes}
          isSubmittingTransfer={actions.isSubmittingTransfer} onSubmit={actions.handleExecuteTransfer}
        />
      )}
      {ItemMovementModalComp && (
        <ItemMovementModalComp
          item={actions.selectedItemForMovements}
          onClose={() => actions.setSelectedItemForMovements(null)}
          transactions={data.transactions}
          currencyDisplay={data.currencyDisplay}
        />
      )}
      {WarehouseAddModalComp && (
        <WarehouseAddModalComp
          isOpen={actions.isAddWarehouseOpen}
          onClose={() => actions.setIsAddWarehouseOpen(false)}
          showToast={showToast}
          onWarehouseAdded={() => data.refreshInventory?.(false)}
        />
      )}
      {WarehouseManageModalComp && (
        <WarehouseManageModalComp
          isOpen={isManageWarehouseOpen}
          onClose={() => setIsManageWarehouseOpen(false)}
          showToast={showToast}
          onWarehouseChanged={() => data.refreshInventory?.(false)}
        />
      )}
      {AddReadyProductModalComp && (
        <AddReadyProductModalComp
          isOpen={isAddReadyModalOpen}
          onClose={() => setIsAddReadyModalOpen(false)}
          showToast={showToast}
          currency={currency}
          onProductCreated={() => { data.refreshInventory?.(false); data.setActiveTab?.('ready_dresses'); }}
        />
      )}
      {HangtagModalComp && hangtagTargetItem && (
        <HangtagModalComp
          isOpen={!!hangtagTargetItem}
          product={hangtagTargetItem}
          onClose={() => setHangtagTargetItem(null)}
        />
      )}
    </div>
  );
}
if (typeof module !== 'undefined' && module.exports) module.exports = Inventory;
export default Inventory;
