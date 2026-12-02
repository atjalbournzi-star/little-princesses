// glass3DScreenGlyphsB.jsx — Layered 3D Glass SVG Glyphs (Finance, Marketing, Executive & Fallback Screens)

import React from 'react';

export const SCREEN_3D_GLYPHS_B = {
  accounts: {
    back: (
      <rect x="4.5" y="4.5" width="15.5" height="16" rx="2.8" />
    ),
    front: (
      <>
        <rect x="3.5" y="3.5" width="15.8" height="16.4" rx="2.8" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <circle cx="8.2" cy="8.4" r="1.8" fill="var(--lp-icon3d-detail-stroke)" />
        <path d="M8.2 10.2v5.4h5.6" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.45" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M8.2 12.2h4.2" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.45" strokeLinecap="round" />
        <circle cx="14.4" cy="12.2" r="1.4" fill="var(--lp-icon3d-detail-stroke)" />
        <circle cx="14.4" cy="15.6" r="1.4" fill="var(--lp-icon3d-detail-stroke)" />
      </>
    ),
  },
  vouchers: {
    back: (
      <rect x="4" y="6" width="16.4" height="12.8" rx="2.8" />
    ),
    front: (
      <>
        <rect x="3" y="4.8" width="17.2" height="13.4" rx="2.8" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <circle cx="11.6" cy="11.5" r="2.8" fill="var(--lp-icon3d-front-glass)" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.4" />
        <path d="M5.6 9h2.2M15.4 14h2.2" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.4" strokeLinecap="round" />
      </>
    ),
  },
  expenses: {
    back: (
      <path d="M5.5 4h13.5v16.5l-2.4-1.6-2.3 1.6-2.3-1.6-2.3 1.6-2.2-1.6L5.5 20.5V4Z" />
    ),
    front: (
      <>
        <path
          d="M4.6 3.2h13.8v16.8l-2.3-1.6-2.3 1.6-2.3-1.6-2.3 1.6-2.3-1.6-2.3 1.6V3.2Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <path d="M7.8 8h7.4M7.8 11.4h7.4M7.8 14.8h4.6" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.4" strokeLinecap="round" />
      </>
    ),
  },
  journal: {
    back: (
      <rect x="5" y="4.2" width="14.8" height="16.8" rx="2.6" />
    ),
    front: (
      <>
        <rect x="4" y="3.2" width="15" height="17.2" rx="2.6" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <path d="M8.5 3.6v16.4M11.2 8.2h5.2M11.2 11.8h5.2M11.2 15.4h4" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.35" strokeLinecap="round" />
      </>
    ),
  },
  reports: {
    back: (
      <rect x="4.2" y="4.2" width="16.2" height="15.8" rx="3" />
    ),
    front: (
      <>
        <rect x="3.2" y="3.4" width="16.4" height="16" rx="3" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <rect x="6.5" y="11.8" width="2.4" height="4.8" rx="0.7" fill="var(--lp-icon3d-detail-stroke)" />
        <rect x="10.2" y="8.4" width="2.4" height="8.2" rx="0.7" fill="var(--lp-icon3d-detail-stroke)" />
        <rect x="13.9" y="10" width="2.4" height="6.6" rx="0.7" fill="var(--lp-icon3d-detail-stroke)" />
        <path d="M6.4 8.6l3.8-2.6 3.2 1.6 3-2.2" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.4" strokeLinecap="round" />
      </>
    ),
  },
  marketing: {
    back: (
      <path d="M19.5 5.2 8 9.2H5.2A2.2 2.2 0 0 0 3 11.4v1.6a2.2 2.2 0 0 0 2.2 2.2H8l11.5 4V5.2Z" />
    ),
    front: (
      <>
        <path
          d="M18.6 4.4 7.6 8.6H4.6A2.2 2.2 0 0 0 2.4 10.8v2.2a2.2 2.2 0 0 0 2.2 2.2h1.4l1.1 3.8h2.2l-.9-3.4 10.2 3.8V4.4Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
        <path d="M21 9.2v5.4" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.65" strokeLinecap="round" />
      </>
    ),
  },
  dashboard: {
    back: (
      <rect x="4.2" y="4.2" width="16.2" height="16.2" rx="3.2" />
    ),
    front: (
      <>
        <rect x="3.2" y="3.4" width="7.2" height="7.2" rx="2" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <rect x="12.6" y="3.4" width="7.2" height="4.8" rx="1.8" fill="var(--lp-icon3d-front-glass)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <rect x="12.6" y="10.2" width="7.2" height="9.4" rx="2" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <rect x="3.2" y="12.6" width="7.2" height="7" rx="2" fill="var(--lp-icon3d-front-glass)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
      </>
    ),
  },
  hr: {
    back: (
      <rect x="4.5" y="4.8" width="15.5" height="15" rx="3" />
    ),
    front: (
      <>
        <rect x="3.4" y="4" width="16" height="15.4" rx="3" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <circle cx="8.6" cy="9.8" r="2.1" fill="var(--lp-icon3d-detail-stroke)" />
        <path d="M5.6 15.8c0-1.7 1.3-2.9 3-2.9s3 1.2 3 2.9" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.4" strokeLinecap="round" />
        <path d="M13.2 9.4h3.8M13.2 12.6h3.8M13.2 15.8h2.6" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.4" strokeLinecap="round" />
      </>
    ),
  },
  settings: {
    back: (
      <circle cx="12.6" cy="12.6" r="7.4" />
    ),
    front: (
      <>
        <path
          d="M12 3.2l1.6 1.9 2.4-.5.6 2.4 2.2 1.1-.8 2.3 1.4 2-1.4 2 .8 2.3-2.2 1.1-.6 2.4-2.4-.5L12 20.8l-1.6-1.9-2.4.5-.6-2.4-2.2-1.1.8-2.3-1.4-2 1.4-2-.8-2.3 2.2-1.1.6-2.4 2.4.5L12 3.2Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.15"
          strokeLinejoin="round"
        />
        <circle cx="12" cy="12" r="3.1" fill="var(--lp-icon3d-front-glass)" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.5" />
      </>
    ),
  },
  fallback: {
    back: (
      <rect x="4.8" y="4.8" width="15" height="15" rx="3.4" />
    ),
    front: (
      <>
        <rect x="3.6" y="3.6" width="15.4" height="15.4" rx="3.4" fill="var(--lp-icon3d-front-fill)" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.2" />
        <path d="M8.5 12h7M12 8.5v7" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.6" strokeLinecap="round" />
      </>
    ),
  },
};
