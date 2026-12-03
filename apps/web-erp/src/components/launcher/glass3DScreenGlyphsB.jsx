// glass3DScreenGlyphsB.jsx  Luxury Fine-Line Crystal Glyphs (Finance, Marketing, Executive)
import React from 'react';
const ACC = 'var(--lp-crystal-icon-accent, #F6D8B4)';
const FILL = 'var(--lp-crystal-icon-fill)';

export const SCREEN_3D_GLYPHS_B = {
  accounts: (
    <>
      <rect x="4.2" y="3.8" width="15.6" height="16.4" rx="2.8" fill={FILL} />
      <circle cx="8.6" cy="8.2" r="1.4" stroke={ACC} />
      <path d="M8.6 9.6v6h4.8M8.6 12.4h3.6" />
      <circle cx="14.6" cy="12.4" r="1.2" stroke={ACC} />
      <circle cx="14.6" cy="15.6" r="1.2" />
    </>
  ),
  vouchers: (
    <>
      <rect x="3.4" y="5.4" width="17.2" height="13.2" rx="2.8" fill={FILL} />
      <circle cx="12" cy="12" r="2.7" stroke={ACC} />
      <path d="M6.4 8.8h1.8M15.8 15.2h1.8" />
      <circle cx="12" cy="12" r="0.7" fill={ACC} stroke="none" />
    </>
  ),
  expenses: (
    <>
      <path d="M5.2 3.6h13.6v16.8l-2.25-1.5-2.3 1.5-2.25-1.5-2.25 1.5-2.3-1.5L5.2 20.4V3.6Z" fill={FILL} />
      <path d="M8.4 8.2h7.2M8.4 11.4h5.4" />
      <path d="M8.4 14.8h4.2m0 0-1.4-1.3m1.4 1.3-1.4 1.3" stroke={ACC} strokeWidth="1.25" />
    </>
  ),
  journal: (
    <>
      <rect x="4.4" y="3.4" width="15.2" height="17.2" rx="2.6" fill={FILL} />
      <path d="M8.8 3.6v16.8M11.6 8.6h4.8M11.6 12h4.8M11.6 15.4h3.2" />
      <path d="M14.8 3.4v3.4l1.2-1 1.2 1V3.4" stroke={ACC} strokeWidth="1.2" />
    </>
  ),
  reports: (
    <>
      <rect x="3.6" y="3.8" width="16.8" height="16.4" rx="3" fill={FILL} />
      <path d="M7.6 16.4v-3.6M12 16.4v-5.8M16.4 16.4v-4.2" />
      <path d="M7.2 9.8 10.6 7.4l3 1.6 3.4-2.4" stroke={ACC} strokeWidth="1.35" />
      <circle cx="17" cy="6.6" r="0.85" fill={ACC} stroke="none" />
    </>
  ),
  marketing: (
    <>
      <path d="M12 3.6 13.6 9.2 19.2 10.8 13.6 12.4 12 18 10.4 12.4 4.8 10.8 10.4 9.2 12 3.6Z" fill={FILL} />
      <path d="M17.6 4.4v2.6M16.3 5.7h2.6M6.4 16.2v2.2M5.3 17.3h2.2" stroke={ACC} strokeWidth="1.2" />
      <circle cx="12" cy="10.8" r="1" fill={ACC} stroke="none" />
    </>
  ),
  dashboard: (
    <>
      <rect x="3.6" y="3.8" width="7.2" height="7.2" rx="2.2" fill={FILL} />
      <rect x="13.2" y="3.8" width="7.2" height="5" rx="2" />
      <rect x="13.2" y="11" width="7.2" height="9.2" rx="2.2" fill={FILL} />
      <rect x="3.6" y="13.2" width="7.2" height="7" rx="2.2" />
      <circle cx="7.2" cy="7.4" r="1" fill={ACC} stroke="none" />
      <path d="M15.4 16.4 16.8 14.8l1.6 1" stroke={ACC} strokeWidth="1.25" />
    </>
  ),
  hr: (
    <>
      <rect x="3.8" y="4.4" width="16.4" height="15.2" rx="3" fill={FILL} />
      <circle cx="8.8" cy="9.8" r="2" stroke={ACC} />
      <path d="M6 15.8c.3-1.6 1.4-2.6 2.8-2.6s2.5 1 2.8 2.6M13.6 9.6h3.6M13.6 12.6h3.6M13.6 15.6h2.4" />
    </>
  ),
  settings: (
    <>
      <circle cx="12" cy="12" r="7.4" fill={FILL} />
      <circle cx="12" cy="12" r="3.2" stroke={ACC} />
      <path d="M12 2.8v2.2M12 19v2.2M2.8 12H5M19 12h2.2M5.5 5.5l1.5 1.5M17 17l1.5 1.5M18.5 5.5 17 7M7 17l-1.5 1.5" strokeWidth="1.25" />
    </>
  ),
  fallback: (
    <>
      <rect x="4.2" y="4.2" width="15.6" height="15.6" rx="3.4" fill={FILL} />
      <path d="M8.8 12h6.4M12 8.8v6.4" stroke={ACC} />
    </>
  ),
};
