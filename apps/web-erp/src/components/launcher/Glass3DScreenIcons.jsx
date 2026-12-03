// Glass3DScreenIcons.jsx  Unified Haute Couture Crystal Screen Icon Resolver
import React from 'react';
import { SCREEN_3D_GLYPHS_A } from './glass3DScreenGlyphsA.jsx';
import { SCREEN_3D_GLYPHS_B } from './glass3DScreenGlyphsB.jsx';

const SCREEN_GLYPH_MAP = { ...SCREEN_3D_GLYPHS_A, ...SCREEN_3D_GLYPHS_B };

export function Glass3DScreenIcon({ screenId, className = 'w-12 h-12' }) {
  const key = String(screenId || '').trim().toLowerCase();
  const glyph = SCREEN_GLYPH_MAP[key] || SCREEN_3D_GLYPHS_B.fallback;
  return (
    <svg viewBox="0 0 24 24" className={`lp-icon-3d-depth ${className}`} aria-hidden="true">
      <g fill="none" stroke="var(--lp-crystal-icon-stroke)" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        {glyph}
      </g>
    </svg>
  );
}
export default Glass3DScreenIcon;
