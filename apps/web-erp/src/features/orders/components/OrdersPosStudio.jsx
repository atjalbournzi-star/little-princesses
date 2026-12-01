import React from 'react';
import { POS } from './POS.jsx';

// src/features/orders/components/OrdersPosStudio.jsx
// واجهة متوافقة تعيد توجيه طلبات الكاشير إلى المكون المعياري الحديث POS

export function OrdersPosStudio(props) {
  const POSComponent = POS;
  if (POSComponent) {
    return <POSComponent {...props} />;
  }
  return null;
}

export default OrdersPosStudio;
