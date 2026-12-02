// glass3DScreenGlyphsA.jsx — Layered 3D Glass SVG Glyphs (Sales, Atelier, Quality, Supply Screens)

import React from 'react';

export const SCREEN_3D_GLYPHS_A = {
  customers: {
    back: (
      <>
        <circle cx="10.2" cy="8.2" r="3.4" />
        <path d="M4.2 19.6c0-3.2 2.7-5.4 6-5.4s6 2.2 6 5.4Z" />
        <circle cx="17.5" cy="9.4" r="2.5" />
      </>
    ),
    front: (
      <>
        <circle cx="9.6" cy="7.6" r="3.5" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <path
          d="M3.4 19.4c0-3.3 2.8-5.6 6.2-5.6s6.2 2.3 6.2 5.6Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <circle cx="16.8" cy="8.8" r="2.4" fill="var(--lp-icon3d-front-glass)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.15" />
        <path d="M16.2 14c2.4.4 4.2 2.2 4.4 4.8" fill="none" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.35" strokeLinecap="round" />
      </>
    ),
  },
  orders: {
    back: (
      <rect x="5" y="4.5" width="14.5" height="16.2" rx="3" />
    ),
    front: (
      <>
        <path
          d="M6.5 7.4V6a5.5 5.5 0 0 1 11 0v1.4h1.6a1.5 1.5 0 0 1 1.48 1.72l-1.15 8.6a2.3 2.3 0 0 1-2.28 1.98H6.85a2.3 2.3 0 0 1-2.28-1.98L3.42 9.12A1.5 1.5 0 0 1 4.9 7.4h1.6Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
        />
        <path d="M9.2 7.4V6a2.8 2.8 0 0 1 5.6 0v1.4" fill="none" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.35" />
        <path d="M9 13.8l2 2 4-4" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      </>
    ),
  },
  products: {
    back: (
      <path d="M4.6 8.6 12 4.2l7.4 4.4v8.2L12 21.2l-7.4-4.4V8.6Z" />
    ),
    front: (
      <>
        <path
          d="M12 2.8 4 7.3v9.2l8 4.5 8-4.5V7.3l-8-4.5Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <path d="M4.4 7.5 12 11.8l7.6-4.3M12 11.8v8.8" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.3" />
        <circle cx="16.5" cy="5.4" r="2.2" fill="var(--lp-icon3d-front-glass)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.15" />
      </>
    ),
  },
  factory: {
    back: (
      <path d="M4 20.5V10.8l5.5 3.2v-3.2l5.5 3.2v-3.2L20.5 14v6.5H4Z" />
    ),
    front: (
      <>
        <path
          d="M3.2 20.2V9.8l5.8 3.4V9.8l5.8 3.4V9.8L20.8 13v7.2H3.2Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <path d="M16.2 9.4V4.4h3.2v6.6" fill="var(--lp-icon3d-front-glass)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" strokeLinejoin="round" />
        <rect x="6.2" y="15.4" width="2.4" height="2.4" rx="0.5" fill="var(--lp-icon3d-detail-stroke)" />
        <rect x="10.8" y="15.4" width="2.4" height="2.4" rx="0.5" fill="var(--lp-icon3d-detail-stroke)" />
        <rect x="15.4" y="15.4" width="2.4" height="2.4" rx="0.5" fill="var(--lp-icon3d-detail-stroke)" />
      </>
    ),
  },
  measurement: {
    back: (
      <rect x="4.5" y="4.2" width="15" height="17" rx="2.6" />
    ),
    front: (
      <>
        <rect
          x="3.6" y="3.2" width="15.4" height="17.4" rx="2.6"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
        />
        <path d="M7.4 7.5h4.2M7.4 10.6h2.8M7.4 13.7h4.2M7.4 16.8h2.8" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.35" strokeLinecap="round" />
        <path d="M14.2 7.5l3.2 8.8m0-8.8-3.2 8.8" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.35" strokeLinecap="round" />
      </>
    ),
  },
  feedback: {
    back: (
      <path d="M12.6 3.6 15 8.5l5.4.8-3.9 3.8.9 5.4-4.8-2.6-4.8 2.6.9-5.4-3.9-3.8 5.4-.8 2.4-4.9Z" />
    ),
    front: (
      <>
        <path
          d="M12 2.8 14.5 7.9l5.6.82-4.05 3.95.96 5.58L12 15.6l-5.01 2.65.96-5.58L3.9 8.72l5.6-.82L12 2.8Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <path d="M9.6 11.4l1.7 1.7 3.3-3.4" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </>
    ),
  },
  inventory: {
    back: (
      <rect x="4.8" y="4.8" width="15" height="15" rx="2.6" />
    ),
    front: (
      <>
        <rect x="3.5" y="4.2" width="16.5" height="4.4" rx="1.4" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <rect x="4.8" y="9.8" width="14" height="10.4" rx="2" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <path d="M9.4 13.5h4.8" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.6" strokeLinecap="round" />
      </>
    ),
  },
  purchases: {
    back: (
      <rect x="4.8" y="5.4" width="15.4" height="13.8" rx="2.8" />
    ),
    front: (
      <>
        <path
          d="M3.4 6.2h2.4l2.2 8.8h9.8l2-6.2H7.6"
          fill="none"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path d="M7.6 8.8h12.2l-1.9 6.2H8l-.4-6.2Z" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.1" />
        <circle cx="9.2" cy="18.6" r="1.7" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.15" />
        <circle cx="17" cy="18.6" r="1.7" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.15" />
      </>
    ),
  },
};
