import React from 'react';
import { CustomerTable } from './CustomerTable.jsx';

// src/features/customers/components/CustomerList.jsx
// Facade & alias for CustomerTable
export function CustomerList(props) {
  const Comp = CustomerTable;
  if (!Comp) return null;
  return <Comp {...props} />;
}

export default CustomerList;
