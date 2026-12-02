import React from 'react';
import { AddReadyProductModal } from './AddReadyProductModal.jsx';
import { InventoryAddItemModal } from './InventoryAddItemModal.jsx';
import { InventoryOpsHubModal } from './InventoryOpsHubModal.jsx';
import { ItemMovementModal } from './ItemMovementModal.jsx';
import { StockAdjustmentModal } from './StockAdjustmentModal.jsx';
import { WarehouseAddModal } from './WarehouseAddModal.jsx';
import { WarehouseManageModal } from './WarehouseManageModal.jsx';
import { WarehouseTransferModal } from './WarehouseTransferModal.jsx';
import { HangtagPrintModal } from '../../orders/components/HangtagPrintModal.jsx';

// src/features/inventory/components/InventoryModals.jsx
// مجمّع النوافذ المنبثقة لوحدة المخزون والمستودعات ومركز العمليات الموحّد

export function InventoryModals({
  inventory,
  currency,
  data,
  actions,
  showToast,
  isManageWarehouseOpen,
  setIsManageWarehouseOpen,
  whRefreshKey,
  setWhRefreshKey,
  isAddReadyModalOpen,
  setIsAddReadyModalOpen,
  isOpsHubOpen,
  onCloseOpsHub,
  hangtagTargetItem,
  setHangtagTargetItem,
}) {
  const handleSelectAdjustItem = (itemId) => {
    const found = (inventory || []).find((i) => String(i.id) === String(itemId));
    if (found) actions.openAdjustModal(found, actions.adjustType);
  };

  return (
    <>
      <InventoryAddItemModal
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

      {!isOpsHubOpen && (
        <StockAdjustmentModal
          adjustingItem={actions.adjustingItem}
          setAdjustingItem={actions.setAdjustingItem}
          adjustType={actions.adjustType}
          setAdjustType={actions.setAdjustType}
          adjustWarehouseId={actions.adjustWarehouseId}
          setAdjustWarehouseId={actions.setAdjustWarehouseId}
          adjustQty={actions.adjustQty}
          setAdjustQty={actions.setAdjustQty}
          adjustReason={actions.adjustReason}
          setAdjustReason={actions.setAdjustReason}
          isSubmittingAdjust={actions.isSubmittingAdjust}
          onSubmit={actions.handleExecuteAdjust}
          currencyDisplay={data.currencyDisplay}
        />
      )}

      {!isOpsHubOpen && (
        <WarehouseTransferModal
          inventory={inventory}
          transferringItem={actions.transferringItem}
          setTransferringItem={actions.setTransferringItem}
          onSelectTransferItem={actions.handleSelectTransferItem}
          transferFrom={actions.transferFrom}
          setTransferFrom={actions.setTransferFrom}
          transferTo={actions.transferTo}
          setTransferTo={actions.setTransferTo}
          transferQty={actions.transferQty}
          setTransferQty={actions.setTransferQty}
          transferNotes={actions.transferNotes}
          setTransferNotes={actions.setTransferNotes}
          isSubmittingTransfer={actions.isSubmittingTransfer}
          onSubmit={actions.handleExecuteTransfer}
        />
      )}

      <InventoryOpsHubModal
        isOpen={isOpsHubOpen}
        onClose={onCloseOpsHub}
        inventory={inventory}
        currencyDisplay={data.currencyDisplay}
        transferringItem={actions.transferringItem}
        onSelectTransferItem={actions.handleSelectTransferItem}
        transferFrom={actions.transferFrom}
        setTransferFrom={actions.setTransferFrom}
        transferTo={actions.transferTo}
        setTransferTo={actions.setTransferTo}
        transferQty={actions.transferQty}
        setTransferQty={actions.setTransferQty}
        transferNotes={actions.transferNotes}
        setTransferNotes={actions.setTransferNotes}
        isSubmittingTransfer={actions.isSubmittingTransfer}
        onSubmitTransfer={actions.handleExecuteTransfer}
        onInitTransfer={() => { if ((inventory || []).length > 0) actions.openTransferModal(null); }}
        adjustingItem={actions.adjustingItem}
        onSelectAdjustItem={handleSelectAdjustItem}
        adjustType={actions.adjustType}
        setAdjustType={actions.setAdjustType}
        adjustWarehouseId={actions.adjustWarehouseId}
        setAdjustWarehouseId={actions.setAdjustWarehouseId}
        adjustQty={actions.adjustQty}
        setAdjustQty={actions.setAdjustQty}
        adjustReason={actions.adjustReason}
        setAdjustReason={actions.setAdjustReason}
        isSubmittingAdjust={actions.isSubmittingAdjust}
        onSubmitAdjust={actions.handleExecuteAdjust}
        onInitAdjust={() => { if ((inventory || []).length > 0) actions.openAdjustModal(inventory[0], actions.adjustType); }}
        onReconcile={actions.handleReconcileGovernance}
      />

      <ItemMovementModal
        item={actions.selectedItemForMovements}
        onClose={() => actions.setSelectedItemForMovements(null)}
        transactions={data.transactions}
        currencyDisplay={data.currencyDisplay}
      />

      <WarehouseManageModal
        isOpen={isManageWarehouseOpen}
        onClose={() => setIsManageWarehouseOpen(false)}
        showToast={showToast}
        refreshKey={whRefreshKey}
        onOpenAddWarehouse={() => actions.setIsAddWarehouseOpen(true)}
        onWarehouseChanged={() => data.refreshInventory?.(false)}
      />

      <WarehouseAddModal
        isOpen={actions.isAddWarehouseOpen}
        onClose={() => actions.setIsAddWarehouseOpen(false)}
        showToast={showToast}
        onWarehouseAdded={() => {
          setWhRefreshKey((k) => k + 1);
          data.refreshInventory?.(false);
        }}
      />

      <AddReadyProductModal
        isOpen={isAddReadyModalOpen}
        onClose={() => setIsAddReadyModalOpen(false)}
        showToast={showToast}
        currency={currency}
        onProductCreated={() => { data.refreshInventory?.(false); data.setActiveTab?.('ready_dresses'); }}
      />

      {hangtagTargetItem && (
        <HangtagPrintModal
          isOpen={Boolean(hangtagTargetItem)}
          product={hangtagTargetItem}
          onClose={() => setHangtagTargetItem(null)}
        />
      )}
    </>
  );
}

export default InventoryModals;
