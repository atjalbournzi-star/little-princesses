import React from 'react';
import { CustomerHistoryModal } from './CustomerHistoryModal.jsx';

// src/features/customers/components/BespokeFinancialModal.jsx
// Facade & alias for CustomerHistoryModal (Bespoke Financial & Order Voucher Modal)
export function BespokeFinancialModal(props) {
  const Comp = CustomerHistoryModal;
  if (!Comp) return null;
  return <Comp {...props} />;
}

export const OrderVoucherModal = CustomerHistoryModal || BespokeFinancialModal;
export const CustomerFinancialModal = CustomerHistoryModal || BespokeFinancialModal;

export default BespokeFinancialModal;
