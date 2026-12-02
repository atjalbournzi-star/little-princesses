// Glass3DScreenIcons.jsx — Unified 3D Glass Screen Icon Resolver for /suite/:suiteId Orbs

import React from 'react';
import { SCREEN_3D_GLYPHS_A } from './glass3DScreenGlyphsA.jsx';
import { SCREEN_3D_GLYPHS_B } from './glass3DScreenGlyphsB.jsx';

const SCREEN_GLYPH_MAP = {
  ...SCREEN_3D_GLYPHS_A,
  ...SCREEN_3D_GLYPHS_B,
};

export function Glass3DScreenIcon({ screenId, className = 'w-14 h-14' }) {
  const key = String(screenId || '').trim().toLowerCase();
  const layer = SCREEN_GLYPH_MAP[key] || SCREEN_3D_GLYPHS_B.fallback;

  return (
    <svg
      viewBox="0 0 24 24"
      className={`lp-icon-3d-depth ${className}`}
      aria-hidden="true"
    >
      <g
        transform="translate(1.2 1.6)"
        fill="var(--lp-icon3d-back-fill)"
        stroke="var(--lp-icon3d-back-stroke)"
        strokeWidth="1"
      >
        {layer.back}
      </g>
      <g>{layer.front}</g>
    </svg>
  );
}

export default Glass3DScreenIcon;
