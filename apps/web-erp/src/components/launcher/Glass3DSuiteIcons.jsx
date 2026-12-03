// Glass3DSuiteIcons.jsx  Haute Couture Fine-Line Crystal & Champagne SVG Icons
import React from 'react';
const ACC = 'var(--lp-crystal-icon-accent, #F6D8B4)';
const FILL = 'var(--lp-crystal-icon-fill)';

const SUITE_CRYSTAL_GLYPHS = {
  sales: (
    <>
      <path d="M5.6 8.4h12.8l1.1 10.2a2 2 0 0 1-2 2.2H6.5a2 2 0 0 1-2-2.2l1.1-10.2Z" fill={FILL} />
      <path d="M8.6 8.4V6.6a3.4 3.4 0 0 1 6.8 0v1.8" />
      <path d="M9.6 12.6 12 14.4l2.4-1.8M12 14.4v2.8" stroke={ACC} strokeWidth="1.2" />
      <circle cx="12" cy="11.4" r="0.85" fill={ACC} stroke="none" />
    </>
  ),
  atelier: (
    <>
      <path d="M9.2 4.2 10.6 7h2.8l1.4-2.8 1.5 1.1-1.6 4.1 3.7 8.8a1.2 1.2 0 0 1-1.1 1.7H6.7a1.2 1.2 0 0 1-1.1-1.7l3.7-8.8-1.6-4.1 1.5-1.1Z" fill={FILL} />
      <path d="M9.2 9.8h5.6" stroke={ACC} strokeWidth="1.35" />
      <path d="M12 10.2v8.8M9.4 18.8c.8-2.6 1.5-5.2 2.6-8.4 1.1 3.2 1.8 5.8 2.6 8.4" strokeWidth="1" opacity="0.72" />
      <path d="M18.6 4.2v2.4M17.4 5.4h2.4" stroke={ACC} strokeWidth="1.15" />
    </>
  ),
  supply: (
    <>
      <path d="M12 3.2 4.4 7.4v9.2L12 20.8l7.6-4.2V7.4L12 3.2Z" fill={FILL} />
      <path d="M4.6 7.5 12 11.6l7.4-4.1M12 11.6v9" />
      <path d="M8.2 5.3 15.8 9.5v3.2" stroke={ACC} strokeWidth="1.25" />
    </>
  ),
  finance: (
    <>
      <path d="M12 3 4.8 6.2v5.4c0 4.6 3 8.1 7.2 9.4 4.2-1.3 7.2-4.8 7.2-9.4V6.2L12 3Z" fill={FILL} />
      <path d="M8.8 15.2v-2.6M12 15.2v-5.2M15.2 15.2v-3.6" stroke={ACC} strokeWidth="1.35" />
      <path d="M8.2 9.4 12 7.2l3.8 2.2" strokeWidth="1.1" opacity="0.82" />
    </>
  ),
  marketing: (
    <>
      <path d="M12 3.4 13.7 9.1 19.4 10.8 13.7 12.5 12 18.2 10.3 12.5 4.6 10.8 10.3 9.1 12 3.4Z" fill={FILL} />
      <path d="M17.8 4.2v2.8M16.4 5.6h2.8M6.2 16.4v2.4M5 17.6h2.4" stroke={ACC} strokeWidth="1.2" />
      <circle cx="12" cy="10.8" r="1.1" fill={ACC} stroke="none" />
    </>
  ),
  executive: (
    <>
      <path d="M4 17.4 3 8.6l4.6 3.1L12 5.4l4.4 6.3 4.6-3.1-1 8.8H4Z" fill={FILL} />
      <path d="M5.2 20h13.6" stroke={ACC} strokeWidth="1.35" />
      <circle cx="12" cy="4.2" r="1" fill={ACC} stroke="none" />
      <circle cx="3" cy="7.4" r="0.8" fill={ACC} stroke="none" />
      <circle cx="21" cy="7.4" r="0.8" fill={ACC} stroke="none" />
    </>
  ),
};

function renderCrystalSuiteGlyph(iconKey) {
  const glyph = SUITE_CRYSTAL_GLYPHS[iconKey] || SUITE_CRYSTAL_GLYPHS.executive;
  return (
    <g fill="none" stroke="var(--lp-crystal-icon-stroke)" strokeWidth="1.32" strokeLinecap="round" strokeLinejoin="round">
      {glyph}
    </g>
  );
}

export function Glass3DSuiteSvgGlyph({ iconKey, x, y, size = 34 }) {
  const half = size / 2;
  return (
    <svg x={Number((x - half).toFixed(2))} y={Number((y - half).toFixed(2))} width={size} height={size} viewBox="0 0 24 24" className="pointer-events-none lp-icon-3d-depth" aria-hidden="true">
      {renderCrystalSuiteGlyph(iconKey)}
    </svg>
  );
}

export function Glass3DSuiteIcon({ iconKey, className = 'w-6 h-6' }) {
  return (
    <svg viewBox="0 0 24 24" className={`lp-icon-3d-depth ${className}`} aria-hidden="true">
      {renderCrystalSuiteGlyph(iconKey)}
    </svg>
  );
}
export default Glass3DSuiteIcon;
