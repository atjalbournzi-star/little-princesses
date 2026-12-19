// main.jsx — Vite SPA Entry Point (Bootstrap polyfills, styles, API interceptor & React 18 root)

import './styles/tailwind.css';
import './styles/base.css';
import './styles/index.css';
import './styles/light-theme.css';
import './styles/motion.css';
import './styles/brandRadialTokens.css';
import './styles/suitePortalTokens.css';
import './styles/enterpriseWorkspaceTokens.css';
import './styles/enterpriseWorkspace.css';
import './styles/enterpriseWorkspaceDark.css';
import './styles/print.css';

import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { initThemeAndResetGuard } from './utils/themeBootstrap.js';
import { installNumeralLocalePolyfill } from './utils/numeralLocalePolyfill.js';
import { installGlobalInputGuard } from './utils/inputSanitizers.js';
import { installApiFetchInterceptor } from './services/api/apiCore.js';
import { syncRatesFromServer } from './services/currency/currencyRates.js';
import { BrandService } from './services/brandService.js';
import { ErrorBoundary } from './components/app/ErrorBoundary.jsx';
import { App } from './App.jsx';
import { CustomerTrackingPortal } from './features/portal/CustomerTrackingPortal.jsx';

initThemeAndResetGuard();
installNumeralLocalePolyfill();
installGlobalInputGuard();
installApiFetchInterceptor();
if (typeof localStorage !== 'undefined' && localStorage.getItem('erp_auth_token')) {
  syncRatesFromServer();
  BrandService.syncFromBackend().catch(() => {});
}

const _trackMatch = typeof window !== 'undefined' ? window.location.pathname.match(/^\/track\/([^/]+)\/?$/) : null;
ReactDOM.createRoot(document.getElementById('root')).render(
  <ErrorBoundary>
    {_trackMatch ? (
      <CustomerTrackingPortal token={decodeURIComponent(_trackMatch[1])} />
    ) : (
      <BrowserRouter>
        <App />
      </BrowserRouter>
    )}
  </ErrorBoundary>
);
