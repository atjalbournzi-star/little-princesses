// RadialBrandPanel.jsx — Pure Luminous Glass Company Identity Lockup Aligned with C-Ring Opening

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

export function RadialBrandPanel({ brandProfile = {} }) {
  const companyName = brandProfile?.name || brandProfile?.company_name || '';
  const tagline = brandProfile?.tagline || '';
  const logoUrl = brandProfile?.logoUrl || brandProfile?.logo_url || '';
  const { primary, secondary } = splitTwoToneTitle(companyName);

  return (
    <section
      className="flex flex-col items-center lg:items-start justify-center gap-3 w-full max-w-[340px] mx-auto lg:mx-0 text-center lg:text-right"
      aria-label="هوية المنشأة"
    >
      {/* Soft Luminous 3D Glass Logo Frame */}
      <div className="lp-brand-glass-frame relative w-20 h-20 sm:w-24 sm:h-24 rounded-3xl flex items-center justify-center shrink-0 overflow-hidden">
        <span
          className="lp-suite-orb-specular absolute top-1 inset-x-2 h-7 rounded-2xl opacity-75"
          aria-hidden="true"
        />
        {logoUrl ? (
          <img
            src={logoUrl}
            alt={companyName}
            className="relative z-10 w-full h-full object-contain p-2"
          />
        ) : (
          <svg
            viewBox="0 0 100 100"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            className="relative z-10 w-12 h-12 lp-radial-text-white lp-icon-3d-depth"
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
        )}
      </div>

      {/* Dynamic Two-Tone Company Name & Calm Description */}
      <div className="flex flex-col min-w-0">
        <h1 className="text-2xl sm:text-3xl lg:text-[34px] font-black leading-[1.18] tracking-tight">
          <span className="lp-radial-text-accent">{primary}</span>
          {secondary && (
            <>
              {' '}
              <span className="lp-radial-text-white">{secondary}</span>
            </>
          )}
        </h1>
        {tagline && (
          <p className="lp-radial-text-muted text-xs sm:text-sm font-medium mt-1.5 leading-relaxed opacity-90">
            {tagline}
          </p>
        )}
      </div>
    </section>
  );
}

export default RadialBrandPanel;
