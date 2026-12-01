import React from 'react';
import { CustomerModal } from './CustomerModal.jsx';

// src/features/customers/components/CustomerBasicInfoModal.jsx
// Facade & alias for CustomerModal (Step 1: Basic Information)
export function CustomerBasicInfoModal(props) {
  const Comp = CustomerModal;
  if (!Comp) return null;
  return <Comp {...props} />;
}

export default CustomerBasicInfoModal;
