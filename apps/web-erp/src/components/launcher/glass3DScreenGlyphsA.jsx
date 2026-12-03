// glass3DScreenGlyphsA.jsx  Luxury Fine-Line Crystal Glyphs (Sales, Atelier, Quality, Supply)
import React from 'react';
const ACC = 'var(--lp-crystal-icon-accent, #F6D8B4)';
const FILL = 'var(--lp-crystal-icon-fill)';

export const SCREEN_3D_GLYPHS_A = {
  customers: (
    <>
      <circle cx="10.2" cy="8.8" r="3.2" fill={FILL} />
      <path d="M4.2 19.6c.4-3.3 2.9-5.2 6-5.2s5.6 1.9 6 5.2Z" fill={FILL} />
      <path d="M8.2 4.8 10.2 3.2l2 1.6" stroke={ACC} strokeWidth="1.25" />
      <circle cx="17.6" cy="10.2" r="2" opacity="0.82" />
      <path d="M17.2 14.8c1.9.4 3.2 1.8 3.5 4.2" opacity="0.82" />
    </>
  ),
  orders: (
    <>
      <path d="M5.6 8.2h12.8l1 10.4a2 2 0 0 1-2 2.2H6.6a2 2 0 0 1-2-2.2l1-10.4Z" fill={FILL} />
      <path d="M8.6 8.2V6.4a3.4 3.4 0 0 1 6.8 0v1.8" />
      <path d="M9.4 14.2 11.2 16l3.6-3.8" stroke={ACC} strokeWidth="1.4" />
    </>
  ),
  products: (
    <>
      <path d="M12 4.6a1.5 1.5 0 0 1 1.5 1.5c0 .9-1.5 1.2-1.5 2.1" stroke={ACC} strokeWidth="1.25" />
      <path d="M12 8.2 6.4 11.4h11.2L12 8.2Z" />
      <path d="M8.8 11.4 6.2 19.4a1.1 1.1 0 0 0 1 1.4h9.6a1.1 1.1 0 0 0 1-1.4l-2.6-8H8.8Z" fill={FILL} />
      <path d="M9.4 14.2h5.2" stroke={ACC} strokeWidth="1.2" />
    </>
  ),
  factory: (
    <>
      <circle cx="7" cy="17.2" r="2.4" fill={FILL} />
      <circle cx="7" cy="6.8" r="2.4" fill={FILL} />
      <path d="M9.1 16 19.2 7.2M9.1 8l10.1 8.8" />
      <path d="M13.6 12h.1M18.6 4.4v2M17.6 5.4h2" stroke={ACC} strokeWidth="1.25" />
      <path d="M14.2 19.4h1.6m1.8 0h1.6" stroke={ACC} strokeWidth="1.2" />
    </>
  ),
  measurement: (
    <>
      <rect x="4.6" y="3.4" width="14.8" height="17.2" rx="2.2" fill={FILL} />
      <path d="M7.2 6.2h2M7.2 6.2v2M16.8 6.2h-2M16.8 6.2v2M7.2 17.8h2M7.2 17.8v-2M16.8 17.8h-2M16.8 17.8v-2" stroke={ACC} strokeWidth="1.25" />
      <path d="M9 12h6M12 9v6" strokeWidth="1.15" />
    </>
  ),
  feedback: (
    <>
      <circle cx="12" cy="10.2" r="5.8" fill={FILL} />
      <path d="M8.8 15.2 7.6 20.6 12 18.6l4.4 2-1.2-5.4" />
      <path d="M9.6 10.4 11.3 12l3.3-3.4" stroke={ACC} strokeWidth="1.4" />
    </>
  ),
  inventory: (
    <>
      <rect x="3.8" y="4.6" width="16.4" height="4.4" rx="2.2" fill={FILL} />
      <rect x="3.8" y="10.4" width="16.4" height="4.4" rx="2.2" fill={FILL} />
      <rect x="5.4" y="16.2" width="13.2" height="3.6" rx="1.8" />
      <circle cx="17.2" cy="6.8" r="0.9" fill={ACC} stroke="none" />
      <circle cx="17.2" cy="12.6" r="0.9" fill={ACC} stroke="none" />
    </>
  ),
  purchases: (
    <>
      <rect x="4.6" y="4.2" width="14.8" height="16.2" rx="2.6" fill={FILL} />
      <path d="M8.4 4.2V3a1.4 1.4 0 0 1 1.4-1.4h4.4A1.4 1.4 0 0 1 15.6 3v1.2" />
      <path d="M8.4 10h7.2M8.4 13.4h4.8" />
      <path d="M13.6 16.2l1.2 1.2 2.4-2.4" stroke={ACC} strokeWidth="1.3" />
    </>
  ),
};
