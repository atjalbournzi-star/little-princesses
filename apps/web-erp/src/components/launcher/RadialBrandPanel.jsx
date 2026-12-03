// RadialBrandPanel.jsx — Circular Crystal Core Identity Lockup (Centered Inside 360° Ring)

import React from 'react';

function splitTwoToneTitle(rawName) {
  const clean = String(rawName || '').trim();
  if (!clean) return { primary: '', secondary: '' };

  if (clean.includes('|')) {
    const parts = clean.split('|').map((s) => s.trim()).filter(Boolean);
    return {
      primary: parts[0] || '',
      secondary: parts.slice(1).join(' | '),
    };
  }

  const words = clean.split(/\s+/).filter(Boolean);
  if (words.length <= 1) return { primary: clean, secondary: '' };
  const splitIdx = Math.ceil(words.length / 2);
  return {
    primary: words.slice(0, splitIdx).join(' '),
    secondary: words.slice(splitIdx).join(' '),
  };
}

function BrandGlyph({ logoUrl, companyName, sizeClass }) {
  if (logoUrl) {
    return (
      <img
        src={logoUrl}
        alt={companyName}
        className={`relative z-10 ${sizeClass} object-contain rounded-full`}
      />
    );
  }
  return (
    <svg
      viewBox="0 0 100 100"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`relative z-10 ${sizeClass} lp-radial-text-white lp-icon-3d-depth`}
      aria-hidden="true"
    >
      <path
        d="M10 56 C18 32 42 28 54 46 C64 62 52 78 39 71 C28 64 34 38 56 28 C74 20 94 34 87 60"
        stroke="currentColor"
        strokeWidth="2.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M32 84 L61.6 32.4 L70.5 17.9 C71.8 15.8 75.8 18.4 74.5 20.5 L65.4 34.8 Z M71.5 20.8 Q66.8 24.5 65.5 30.4 Q70.2 26.7 71.5 20.8 Z"
        fill="currentColor"
      />
    </svg>
  );
}

export function RadialBrandPanel({ brandProfile = {}, variant = 'core' }) {
  const companyName = brandProfile?.name || brandProfile?.company_name || '';
  const tagline = brandProfile?.tagline || '';
  const logoUrl = brandProfile?.logoUrl || brandProfile?.logo_url || '';
  const { primary, secondary } = splitTwoToneTitle(companyName);

  if (variant === 'compact') {
    return (
      <section
        className="flex flex-col items-center justify-center gap-2.5 text-center mx-auto max-w-xs"
        aria-label="هوية المنشأة"
      >
        <div className="lp-crystal-core relative w-24 h-24 rounded-full flex items-center justify-center overflow-hidden">
          <span className="lp-crystal-core-ring absolute inset-2 rounded-full" aria-hidden="true" />
          <span className="lp-suite-orb-specular absolute top-1 inset-x-4 h-7 rounded-full opacity-80" aria-hidden="true" />
          <BrandGlyph logoUrl={logoUrl} companyName={companyName} sizeClass="w-12 h-12" />
        </div>
        <h1 className="text-xl font-black leading-snug">
          <span className="lp-radial-text-accent">{primary}</span>
          {secondary && (
            <>
              {' '}
              <span className="lp-radial-text-white">{secondary}</span>
            </>
          )}
        </h1>
        {tagline && (
          <p className="lp-radial-text-muted text-xs font-medium opacity-85">{tagline}</p>
        )}
      </section>
    );
  }

  return (
    <section
      className="lp-crystal-core relative w-full h-full rounded-full flex flex-col items-center justify-center gap-2 px-5 text-center overflow-hidden select-none"
      aria-label="هوية المنشأة"
      data-testid="radial-brand-core"
    >
      <span className="lp-crystal-core-ring absolute inset-2.5 rounded-full pointer-events-none" aria-hidden="true" />
      <span className="lp-suite-orb-specular absolute top-2 inset-x-8 h-12 rounded-full opacity-85" aria-hidden="true" />

      <BrandGlyph logoUrl={logoUrl} companyName={companyName} sizeClass="w-12 h-12 xl:w-14 xl:h-14 shrink-0" />

      <div className="relative z-10 flex flex-col items-center min-w-0 max-w-full">
        <h1 className="text-sm lg:text-[15px] xl:text-base font-black leading-tight tracking-tight break-words">
          <span className="lp-radial-text-accent">{primary}</span>
          {secondary && (
            <>
              {' '}
              <span className="lp-radial-text-white">{secondary}</span>
            </>
          )}
        </h1>
        {tagline && (
          <p className="lp-radial-text-muted text-[10px] xl:text-[11px] font-medium mt-1 leading-snug opacity-85">
            {tagline}
          </p>
        )}
      </div>
    </section>
  );
}

export default RadialBrandPanel;
