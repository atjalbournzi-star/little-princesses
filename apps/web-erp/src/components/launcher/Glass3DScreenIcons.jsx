// Glass3DScreenIcons.jsx  Unified Haute Couture Crystal Screen Icon Resolver
import React from 'react';
import { SCREEN_3D_GLYPHS_A } from './glass3DScreenGlyphsA.jsx';
import { SCREEN_3D_GLYPHS_B } from './glass3DScreenGlyphsB.jsx';

const ACC = 'var(--lp-crystal-icon-accent, #F6D8B4)';
const FILL = 'var(--lp-crystal-icon-fill)';

const EXTRA_SCREEN_GLYPHS = {
  treasury_ops: (
    <>
      <rect x="2.8" y="5.6" width="18.4" height="12.8" rx="2.2" fill={FILL} />
      <path d="M2.8 9.6h18.4" stroke={ACC} strokeWidth="1.25" />
      <path d="M6.2 13.4h5.2M6.2 15.8h3.4" strokeWidth="1.15" opacity="0.88" />
      <path d="m14.2 14.4 1.6 1.6 3-3.2" stroke={ACC} strokeWidth="1.35" />
    </>
  ),
  fixed_assets: (
    <>
      <path d="M3.6 9.2 12 4.2l8.4 5H3.6Z" fill={FILL} />
      <path d="M5.6 9.2v8.6M9.8 9.2v8.6M14.2 9.2v8.6M18.4 9.2v8.6" />
      <path d="M3.4 17.8h17.2M2.8 20h18.4" stroke={ACC} strokeWidth="1.35" />
      <circle cx="12" cy="7.1" r="0.8" fill={ACC} stroke="none" />
    </>
  ),
};

const SCREEN_GLYPH_MAP = { ...SCREEN_3D_GLYPHS_A, ...SCREEN_3D_GLYPHS_B, ...EXTRA_SCREEN_GLYPHS };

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
