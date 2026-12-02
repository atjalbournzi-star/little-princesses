// RadialBrandPanel.jsx — Two-Tone Company Profile Identity & Interactive Sub-Screens Glass Panel

import React from 'react';
import { SuiteCardIcon } from './SuiteIcons.jsx';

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

function formatScreenCount(count) {
  if (count === 1) return 'شاشة واحدة';
  if (count === 2) return 'شاشتان';
  if (count >= 3 && count <= 10) return `${count} شاشات`;
  return `${count} شاشة`;
}

export function RadialBrandPanel({
  brandProfile = {},
  activeSuite = null,
  onSelectTab = () => {},
  showPreviewPanel = true,
}) {
  const companyName = brandProfile?.name || brandProfile?.company_name || '';
  const tagline = brandProfile?.tagline || '';
  const logoUrl = brandProfile?.logoUrl || brandProfile?.logo_url || '';
  const { primary, secondary } = splitTwoToneTitle(companyName);

  return (
    <section
      className="flex flex-col justify-center gap-5 w-full max-w-[460px] mx-auto lg:mx-0"
      aria-label="هوية المنشأة وقائمة الجناح"
    >
      {/* Elevated Two-Tone Dynamic Brand Lockup */}
      <div className="flex items-center gap-4">
        <div
          className="w-20 h-20 rounded-2xl flex items-center justify-center shrink-0 overflow-hidden shadow-xl border backdrop-blur-md"
          style={{
            backgroundColor: 'var(--lp-radial-pill-bg)',
            borderColor: 'var(--lp-radial-glass-border-hover)',
          }}
        >
          {logoUrl ? (
            <img src={logoUrl} alt={companyName} className="w-full h-full object-contain p-2" />
          ) : (
            <svg viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" className="w-12 h-12 lp-radial-text-white">
              <path d="M10 56 C18 32 42 28 54 46 C64 62 52 78 39 71 C28 64 34 38 56 28 C74 20 94 34 87 60" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
              <path fillRule="evenodd" clipRule="evenodd" d="M32 84 L61.6 32.4 L70.5 17.9 C71.8 15.8 75.8 18.4 74.5 20.5 L65.4 34.8 Z M71.5 20.8 Q66.8 24.5 65.5 30.4 Q70.2 26.7 71.5 20.8 Z" fill="currentColor" />
            </svg>
          )}
        </div>

        <div className="flex flex-col min-w-0">
          <h1 className="text-3xl sm:text-[34px] font-black leading-tight tracking-tight">
            <span className="lp-radial-text-accent">{primary}</span>
            {secondary && (
              <>
                {' '}
                <span className="lp-radial-text-white">{secondary}</span>
              </>
            )}
          </h1>
          {tagline && (
            <p className="lp-radial-text-muted text-xs sm:text-sm font-medium mt-1.5 leading-relaxed">
              {tagline}
            </p>
          )}
        </div>
      </div>

      {/* Glass Interactive Sub-Screens Preview Area */}
      {showPreviewPanel && (activeSuite ? (
        <div className="lp-radial-glass-panel rounded-2xl p-4 sm:p-5 flex flex-col gap-3.5">
          <div className="flex items-center gap-3 border-b border-white/15 pb-3">
            <div
              className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 shadow-md"
              style={{
                background: 'linear-gradient(135deg, var(--lp-wedge-start) 0%, var(--lp-wedge-end) 100%)',
              }}
            >
              <SuiteCardIcon iconKey={activeSuite.iconKey} className="w-5 h-5" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="lp-radial-text-white text-base sm:text-lg font-extrabold leading-snug">
                  {activeSuite.title}
                </h2>
                <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-white/10 border border-white/15 lp-radial-text-accent shrink-0">
                  {formatScreenCount(activeSuite.screens.length)}
                </span>
              </div>
              <p className="lp-radial-text-muted text-xs leading-relaxed mt-0.5">
                {activeSuite.subtitle}
              </p>
            </div>
          </div>

          <div className="flex flex-col gap-2">
            {activeSuite.screens.map((screen) => {
              const ScreenIcon = screen.icon;
              return (
                <button
                  key={screen.id}
                  type="button"
                  onClick={() => onSelectTab(screen.id)}
                  className="group lp-radial-subscreen-btn no-lift w-full text-right px-3 py-2 rounded-xl flex items-center justify-between gap-3 cursor-pointer"
                >
                  <span className="flex items-center gap-2.5">
                    <span className="w-8 h-8 rounded-lg bg-white/10 border border-white/15 flex items-center justify-center shrink-0 transition-colors group-hover:bg-white/20">
                      {ScreenIcon && <ScreenIcon className="w-4 h-4 shrink-0" />}
                    </span>
                    <span className="text-[13.5px] sm:text-sm font-bold leading-snug">
                      {screen.label}
                    </span>
                  </span>
                  <svg
                    viewBox="0 0 20 20"
                    fill="none"
                    className="w-4 h-4 shrink-0 opacity-65 transition-all duration-200 group-hover:opacity-100 group-hover:-translate-x-1"
                    aria-hidden="true"
                  >
                    <path
                      d="M12.5 5L7.5 10L12.5 15"
                      stroke="currentColor"
                      strokeWidth="1.9"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="lp-radial-glass-panel rounded-2xl p-5 text-xs lp-radial-text-muted">
          لا توجد أقسام متاحة لصلاحيات هذا الحساب.
        </div>
      ))}
    </section>
  );
}

export default RadialBrandPanel;
