// MainLayout.jsx — Main Application Layout Facade (ES Module)

import React from 'react';
import { AppLayout } from './AppLayout.jsx';

export function MainLayout(props) {
  return <AppLayout {...props} />;
}

export default MainLayout;
