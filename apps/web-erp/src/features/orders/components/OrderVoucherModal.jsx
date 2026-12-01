import React from 'react';
import { Orders } from '../../Orders.jsx';
import { BespokeFinancialModal, CustomerHistoryModal } from '../../customers/components/CustomerHistoryModal.jsx';

// src/features/orders/components/OrderVoucherModal.jsx
// Facade & alias for Bespoke Financial Modal in Orders module
export function OrderVoucherModal(props) {
  const Comp = BespokeFinancialModal || CustomerHistoryModal;
  if (!Comp) return null;
  return <Comp {...props} />;
}

export default OrderVoucherModal;
