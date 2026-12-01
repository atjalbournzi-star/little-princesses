// Sidebar.jsx — Collapsible Navigation Sidebar Facade (ES Module)

import React from 'react';
import { AppSidebar } from './layout/AppSidebar.jsx';

export function Sidebar(props) {
  return <AppSidebar {...props} />;
}

export default Sidebar;
