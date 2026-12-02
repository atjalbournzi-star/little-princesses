// SuiteIcons.jsx — Crisp Solid White Glyph Icons for the 6 Radial Suites

import React from 'react';

const GLYPH_PATHS = {
  // Sales & Customers: Solid shopping bag with handle cutout
  sales: (
    <path
      fillRule="evenodd"
      clipRule="evenodd"
      d="M7 7V6a5 5 0 0 1 10 0v1h2.2a1.8 1.8 0 0 1 1.78 2.07l-1.35 9.5A2.5 2.5 0 0 1 17.16 21H6.84a2.5 2.5 0 0 1-2.47-2.43l-1.35-9.5A1.8 1.8 0 0 1 4.8 7H7Zm2 0h6V6a3 3 0 0 0-6 0v1Zm1.25 4.25a1.25 1.25 0 1 0-2.5 0 1.25 1.25 0 0 0 2.5 0Zm6 0a1.25 1.25 0 1 0-2.5 0 1.25 1.25 0 0 0 2.5 0Z"
      fill="currentColor"
    />
  ),
  // Atelier & Tailoring: Solid haute-couture dress silhouette
  atelier: (
    <path
      d="M8.5 2.5L10 6h4l1.5-3.5 2.2 1.2L15.6 9l.8 2.2L20 19.5c.3.7-.2 1.5-1 1.5H5c-.8 0-1.3-.8-1-1.5L7.6 11.2 8.4 9 6.3 3.7 8.5 2.5ZM8.6 9.5h6.8v1.3H8.6V9.5Z"
      fill="currentColor"
    />
  ),
  // Inventory & Supply Chain: Solid stacked warehouse cube / box
  supply: (
    <path
      fillRule="evenodd"
      clipRule="evenodd"
      d="M12 2.2 3.5 6.8v10.4L12 21.8l8.5-4.6V6.8L12 2.2Zm0 2.25 5.95 3.22-2.2 1.19L9.8 5.64 12 4.45Zm-6.5 4.3 5.5 2.98v7.05l-5.5-2.98V8.75Zm13 0v7.05l-5.5 2.98v-7.05l5.5-2.98Z"
      fill="currentColor"
    />
  ),
  // Accounting & Finance: Solid ledger / financial bar-chart monument
  finance: (
    <path
      fillRule="evenodd"
      clipRule="evenodd"
      d="M4 3.5A1.5 1.5 0 0 1 5.5 2h9.38a1.5 1.5 0 0 1 1.06.44l3.62 3.62A1.5 1.5 0 0 1 20 7.12V20.5a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 20.5v-17Zm4 13.5v-3.5h2V17H8Zm3.25 0v-6.5h2V17h-2Zm3.25 0v-4.75h2V17h-2ZM8 8.25h5.5v1.6H8v-1.6Z"
      fill="currentColor"
    />
  ),
  // Marketing & Growth: Solid megaphone / growth broadcast
  marketing: (
    <path
      d="M19.5 4.2a1.2 1.2 0 0 0-1.35-.24L7.4 8.5H4.5A2.5 2.5 0 0 0 2 11v2a2.5 2.5 0 0 0 2.5 2.5h1.1l1.25 4.25a1.2 1.2 0 0 0 1.15.86h1.6a1.1 1.1 0 0 0 1.05-1.42l-.96-3.19 8.46 3.57a1.2 1.2 0 0 0 1.67-1.1V5.22a1.2 1.2 0 0 0-.32-1.02ZM21.2 9.2a.9.9 0 0 1 1.3.8v4a.9.9 0 0 1-1.3.8v-5.6Z"
      fill="currentColor"
    />
  ),
  // Executive & Leadership: Solid royal crown / command
  executive: (
    <path
      d="M3.2 7.6a1.1 1.1 0 0 1 1.72-.48l3.78 2.9 2.42-4.88a1.05 1.05 0 0 1 1.76 0l2.42 4.88 3.78-2.9a1.1 1.1 0 0 1 1.72 1.12L19.1 16.8a1.5 1.5 0 0 1-1.47 1.2H6.37A1.5 1.5 0 0 1 4.9 16.8L3.2 7.6ZM5.2 19.5a1 1 0 0 1 1-1h11.6a1 1 0 1 1 0 2H6.2a1 1 0 0 1-1-1Z"
      fill="currentColor"
    />
  ),
};

export function SuiteSvgGlyph({ iconKey, x, y, size = 30 }) {
  const glyph = GLYPH_PATHS[iconKey] || GLYPH_PATHS.executive;
  const half = size / 2;
  return (
    <svg
      x={Number((x - half).toFixed(2))}
      y={Number((y - half).toFixed(2))}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      className="pointer-events-none"
      style={{ color: 'var(--lp-white)' }}
      aria-hidden="true"
    >
      {glyph}
    </svg>
  );
}

export function SuiteCardIcon({ iconKey, className = 'w-6 h-6' }) {
  const glyph = GLYPH_PATHS[iconKey] || GLYPH_PATHS.executive;
  return (
    <svg viewBox="0 0 24 24" className={className} style={{ color: 'var(--lp-white)' }} aria-hidden="true">
      {glyph}
    </svg>
  );
}

export default SuiteSvgGlyph;
