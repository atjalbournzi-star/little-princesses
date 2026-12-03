// Glass3DSuiteIcons.jsx — Luminous Pure-White Linear Crystal SVG Icons for the 6 ERP Suites

import React from 'react';

const SUITE_CRYSTAL_GLYPHS = {
  sales: (
    <>
      <path
        d="M7.2 8V6.2a4.8 4.8 0 0 1 9.6 0V8h2a1.6 1.6 0 0 1 1.58 1.85l-1.22 8.5A2.2 2.2 0 0 1 16.98 20.2H7.02a2.2 2.2 0 0 1-2.18-1.85l-1.22-8.5A1.6 1.6 0 0 1 5.2 8h2Z"
        fill="var(--lp-crystal-icon-fill)"
      />
      <path d="M9.4 12.2v.6M14.6 12.2v.6" strokeLinecap="round" />
    </>
  ),
  atelier: (
    <>
      <path
        d="M8.6 3.2 10 6.4h4l1.4-3.2 2.1 1.15-2 5.1.75 1.95 3.15 7.45a1.15 1.15 0 0 1-1.06 1.6H5.66a1.15 1.15 0 0 1-1.06-1.6l3.15-7.45.75-1.95-2-5.1L8.6 3.2Z"
        fill="var(--lp-crystal-icon-fill)"
      />
      <path d="M8.6 10h6.8M12 10.6v8.2" strokeLinecap="round" />
    </>
  ),
  supply: (
    <>
      <path
        d="M12 3 4.2 7.3v9.4L12 21l7.8-4.3V7.3L12 3Z"
        fill="var(--lp-crystal-icon-fill)"
      />
      <path d="M4.5 7.5 12 11.7l7.5-4.2M12 11.7v9M8.3 5.2l7.4 4.1" strokeLinecap="round" />
    </>
  ),
  finance: (
    <>
      <path
        d="M5 4.2A1.8 1.8 0 0 1 6.8 2.4h7.9a1.8 1.8 0 0 1 1.27.53l2.7 2.7a1.8 1.8 0 0 1 .53 1.27v12.9a1.8 1.8 0 0 1-1.8 1.8H6.8A1.8 1.8 0 0 1 5 19.8V4.2Z"
        fill="var(--lp-crystal-icon-fill)"
      />
      <path d="M8.4 8h4.8M8.8 17v-3.4M12 17v-5.8M15.2 17v-4.4" strokeLinecap="round" />
    </>
  ),
  marketing: (
    <>
      <path
        d="M18.6 4.8a1.1 1.1 0 0 0-1.26-.22L7.5 8.8H5a2.2 2.2 0 0 0-2.2 2.2v2A2.2 2.2 0 0 0 5 15.2h1.2l1.1 3.7a1 1 0 0 0 .96.7h1.4a.9.9 0 0 0 .86-1.18l-.84-2.82 7.66 3.18a1.1 1.1 0 0 0 1.52-1.02V5.74a1.1 1.1 0 0 0-.26-.94Z"
        fill="var(--lp-crystal-icon-fill)"
      />
      <path d="M7.6 9v6M21.2 9.4v5.2" strokeLinecap="round" />
    </>
  ),
  executive: (
    <>
      <path
        d="M3.6 8a1.05 1.05 0 0 1 1.66-.44l3.54 2.74L11.12 5.6a1 1 0 0 1 1.76 0l2.32 4.7 3.54-2.74a1.05 1.05 0 0 1 1.66 1.08l-1.56 7.9a1.4 1.4 0 0 1-1.37 1.14H6.53a1.4 1.4 0 0 1-1.37-1.14L3.6 8Z"
        fill="var(--lp-crystal-icon-fill)"
      />
      <path d="M6.5 20.2h11M12 12.8v.2" strokeLinecap="round" />
    </>
  ),
};

function renderCrystalSuiteGlyph(iconKey) {
  const glyph = SUITE_CRYSTAL_GLYPHS[iconKey] || SUITE_CRYSTAL_GLYPHS.executive;
  return (
    <g
      fill="none"
      stroke="var(--lp-crystal-icon-stroke)"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {glyph}
    </g>
  );
}

export function Glass3DSuiteSvgGlyph({ iconKey, x, y, size = 34 }) {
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
      {renderCrystalSuiteGlyph(iconKey)}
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
      {renderCrystalSuiteGlyph(iconKey)}
    </svg>
  );
}

export default Glass3DSuiteIcon;
