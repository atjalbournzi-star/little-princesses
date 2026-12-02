// Glass3DSuiteIcons.jsx — Multi-Layered 3D Glass SVG Icons for the 6 ERP Suites

import React from 'react';

const SUITE_3D_LAYERS = {
  sales: {
    back: (
      <path d="M8.5 8.5V7a4.5 4.5 0 0 1 9 0v1.5h2a1.6 1.6 0 0 1 1.58 1.84l-1.2 8.4a2.2 2.2 0 0 1-2.18 1.9H8.3a2.2 2.2 0 0 1-2.18-1.9l-1.2-8.4A1.6 1.6 0 0 1 6.5 8.5h2Z" />
    ),
    front: (
      <>
        <path
          d="M6.8 7.5V6.2a5.2 5.2 0 0 1 10.4 0v1.3h1.8a1.7 1.7 0 0 1 1.68 1.94l-1.24 8.7A2.4 2.4 0 0 1 17.06 20.2H6.94a2.4 2.4 0 0 1-2.38-2.06L3.32 9.44A1.7 1.7 0 0 1 5 7.5h1.8Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.15"
        />
        <path d="M9 7.5V6.2a3 3 0 0 1 6 0v1.3" fill="none" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.4" strokeLinecap="round" />
        <circle cx="9.6" cy="12" r="1.15" fill="var(--lp-icon3d-detail-stroke)" />
        <circle cx="14.4" cy="12" r="1.15" fill="var(--lp-icon3d-detail-stroke)" />
      </>
    ),
  },
  atelier: {
    back: (
      <path d="M10.2 3.8 11.4 7h4.2l1.2-3.2 2 1.1-1.9 4.8.7 2 3.2 7.5c.26.64-.2 1.35-.9 1.35H7.1c-.7 0-1.16-.71-.9-1.35l3.2-7.5.7-2-1.9-4.8 2-1.1Z" />
    ),
    front: (
      <>
        <path
          d="M8.4 2.6 9.8 6.1h4.4l1.4-3.5 2.1 1.15L15.6 9l.75 2.1 3.35 7.9c.3.7-.2 1.5-.98 1.5H5.28c-.78 0-1.28-.8-.98-1.5l3.35-7.9L8.4 9 6.3 3.75 8.4 2.6Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.15"
          strokeLinejoin="round"
        />
        <path d="M8.6 9.8h6.8" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.35" strokeLinecap="round" />
        <path d="M12 10.6v8.2" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.1" strokeLinecap="round" opacity="0.6" />
      </>
    ),
  },
  supply: {
    back: (
      <path d="M13.5 3.6 21 7.6v9.2l-7.5 4-7.5-4V7.6l7.5-4Z" />
    ),
    front: (
      <>
        <path
          d="M12 2.4 3.8 6.9v9.8L12 21.2l8.2-4.5V6.9L12 2.4Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.15"
          strokeLinejoin="round"
        />
        <path d="M4.2 7.1 12 11.4l7.8-4.3M12 11.4v9.4" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.3" strokeLinejoin="round" />
        <path d="M8 4.7 15.8 9" fill="none" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.15" strokeLinecap="round" opacity="0.7" />
      </>
    ),
  },
  finance: {
    back: (
      <rect x="6" y="4.2" width="14.5" height="17.2" rx="2.4" />
    ),
    front: (
      <>
        <path
          d="M4.5 3.8A1.8 1.8 0 0 1 6.3 2h8.8a1.8 1.8 0 0 1 1.27.53l2.9 2.9A1.8 1.8 0 0 1 19.8 6.7v12.8a1.8 1.8 0 0 1-1.8 1.8H6.3a1.8 1.8 0 0 1-1.8-1.8V3.8Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.15"
        />
        <rect x="7.8" y="13.2" width="2" height="4.2" rx="0.6" fill="var(--lp-icon3d-detail-stroke)" />
        <rect x="11" y="10.2" width="2" height="7.2" rx="0.6" fill="var(--lp-icon3d-detail-stroke)" />
        <rect x="14.2" y="11.6" width="2" height="5.8" rx="0.6" fill="var(--lp-icon3d-detail-stroke)" />
        <path d="M8 7.6h5.6" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.4" strokeLinecap="round" />
      </>
    ),
  },
  marketing: {
    back: (
      <path d="M20.2 5.4c0-.9-.92-1.48-1.74-1.1L8.4 8.9H5.6A2.2 2.2 0 0 0 3.4 11.1v1.8a2.2 2.2 0 0 0 2.2 2.2h2.8l10.06 4.6c.82.38 1.74-.2 1.74-1.1V5.4Z" />
    ),
    front: (
      <>
        <path
          d="M18.8 4.4a1.15 1.15 0 0 0-1.3-.22L7.3 8.6H4.6A2.3 2.3 0 0 0 2.3 10.9v2.2a2.3 2.3 0 0 0 2.3 2.3h1.2l1.2 4a1.1 1.1 0 0 0 1.06.8h1.5a1 1 0 0 0 .96-1.3l-.9-3 7.88 3.36a1.15 1.15 0 0 0 1.6-1.06V5.34a1.15 1.15 0 0 0-.3-.94Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.15"
        />
        <path d="M21 9.2v5.6" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.7" strokeLinecap="round" />
        <path d="M7.6 9v6" stroke="var(--lp-icon3d-detail-stroke)" strokeWidth="1.2" opacity="0.65" />
      </>
    ),
  },
  executive: {
    back: (
      <path d="M4.8 9.1a1 1 0 0 1 1.56-.42l3.44 2.64L12.1 6.7a1 1 0 0 1 1.8 0l2.3 4.62 3.44-2.64a1 1 0 0 1 1.56 1.02l-1.55 8a1.4 1.4 0 0 1-1.37 1.1H7.72a1.4 1.4 0 0 1-1.37-1.1l-1.55-8Z" />
    ),
    front: (
      <>
        <path
          d="M3.4 7.7a1.1 1.1 0 0 1 1.72-.48l3.74 2.86 2.28-4.66a1 1 0 0 1 1.72 0l2.28 4.66 3.74-2.86a1.1 1.1 0 0 1 1.72 1.12l-1.64 8.26a1.45 1.45 0 0 1-1.42 1.16H6.46a1.45 1.45 0 0 1-1.42-1.16L3.4 7.7Z"
          fill="var(--lp-icon3d-front-fill)"
          stroke="var(--lp-icon3d-rim-stroke)"
          strokeWidth="1.15"
          strokeLinejoin="round"
        />
        <path d="M6.4 19.8h11.2" stroke="var(--lp-icon3d-rim-stroke)" strokeWidth="1.7" strokeLinecap="round" />
        <circle cx="12" cy="13.2" r="1.3" fill="var(--lp-icon3d-detail-stroke)" />
      </>
    ),
  },
};

function renderLayeredSuiteGlyph(iconKey) {
  const layer = SUITE_3D_LAYERS[iconKey] || SUITE_3D_LAYERS.executive;
  return (
    <>
      <g
        transform="translate(1.2 1.6)"
        fill="var(--lp-icon3d-back-fill)"
        stroke="var(--lp-icon3d-back-stroke)"
        strokeWidth="1"
      >
        {layer.back}
      </g>
      <g>{layer.front}</g>
    </>
  );
}

export function Glass3DSuiteSvgGlyph({ iconKey, x, y, size = 38 }) {
  const half = size / 2;
  return (
    <svg
      x={Number((x - half).toFixed(2))}
      y={Number((y - half).toFixed(2))}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      className="pointer-events-none lp-icon-3d-depth"
      aria-hidden="true"
    >
      {renderLayeredSuiteGlyph(iconKey)}
    </svg>
  );
}

export function Glass3DSuiteIcon({ iconKey, className = 'w-6 h-6' }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={`lp-icon-3d-depth ${className}`}
      aria-hidden="true"
    >
      {renderLayeredSuiteGlyph(iconKey)}
    </svg>
  );
}

export default Glass3DSuiteIcon;
