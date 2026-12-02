// RadialRingSvg.jsx — Interactive 1..6 Sector Glossy Magenta C-Ring with Callouts

import React, { useMemo } from 'react';
import { RADIAL_VIEWBOX, computeRadialLayout } from './radialGeometry.js';
import { SuiteSvgGlyph } from './SuiteIcons.jsx';

export function RadialRingSvg({
  suites = [],
  activeSuiteId,
  onHoverSuite = () => {},
  onSelectSuite = () => {},
}) {
  const sectors = useMemo(
    () => computeRadialLayout(suites, RADIAL_VIEWBOX),
    [suites]
  );

  return (
    <div className="relative w-full flex items-center justify-center select-none">
      <div
        className="lp-radial-ring-halo pointer-events-none absolute w-[420px] h-[420px] sm:w-[480px] sm:h-[480px] rounded-full"
        aria-hidden="true"
      />
      <svg
        viewBox={`0 0 ${RADIAL_VIEWBOX.width} ${RADIAL_VIEWBOX.height}`}
        className="relative z-10 w-full max-w-[560px] lg:w-[550px] xl:w-[580px] h-auto overflow-visible"
        role="group"
        aria-label="أجنحة النظام الدائرية"
      >
        <defs>
          <linearGradient id="lp-wedge-grad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-wedge-start)" />
            <stop offset="100%" stopColor="var(--lp-wedge-end)" />
          </linearGradient>

          <linearGradient id="lp-wedge-hover-grad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-wedge-end)" />
            <stop offset="100%" stopColor="var(--lp-wedge-hover)" />
          </linearGradient>

          <filter id="lp-wedge-shadow" x="-22%" y="-22%" width="144%" height="144%">
            <feDropShadow dx="0" dy="10" stdDeviation="10" floodColor="#1E0217" floodOpacity="0.52" />
          </filter>

          <filter id="lp-wedge-glow" x="-28%" y="-28%" width="156%" height="156%">
            <feDropShadow dx="0" dy="8" stdDeviation="13" floodColor="#F57CD5" floodOpacity="0.62" />
          </filter>
        </defs>

        {sectors.map(({ suite, path, iconPos, hoverOffset, callout }) => {
          const isActive = activeSuiteId === suite.id;
          const hasActive = Boolean(activeSuiteId);
          const transformStyle = isActive
            ? `translate(${hoverOffset.dx}px, ${hoverOffset.dy}px)`
            : 'translate(0px, 0px)';

          return (
            <g
              key={suite.id}
              className="lp-radial-wedge-group"
              style={{
                transform: transformStyle,
                filter: isActive ? 'url(#lp-wedge-glow)' : 'url(#lp-wedge-shadow)',
                opacity: isActive || !hasActive ? 1 : 0.88,
              }}
              tabIndex={0}
              role="button"
              aria-label={`${suite.title} (${suite.screens.length} شاشات)`}
              aria-pressed={isActive}
              onMouseEnter={() => onHoverSuite(suite.id)}
              onFocus={() => onHoverSuite(suite.id)}
              onClick={() => onSelectSuite(suite)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelectSuite(suite);
                }
              }}
            >
              <path
                d={path}
                fill={isActive ? 'url(#lp-wedge-hover-grad)' : 'url(#lp-wedge-grad)'}
                stroke={isActive ? 'var(--lp-wedge-active-stroke)' : 'var(--lp-wedge-stroke)'}
                strokeWidth={isActive ? '1.6' : '1'}
              />

              <SuiteSvgGlyph
                iconKey={suite.iconKey}
                x={iconPos.x}
                y={iconPos.y}
                size={36}
              />

              <polyline
                points={`${callout.x1},${callout.y1} ${callout.elbowX},${callout.elbowY} ${callout.x2},${callout.y2}`}
                fill="none"
                className="lp-radial-callout-line"
                stroke={isActive ? 'var(--lp-white)' : 'var(--lp-callout-stroke)'}
                strokeWidth={isActive ? '1.8' : '1.3'}
                strokeLinecap="round"
                strokeLinejoin="round"
                opacity={isActive ? 1 : 0.85}
              />

              <circle
                cx={callout.circleX}
                cy={callout.circleY}
                r="4"
                fill="none"
                stroke={isActive ? 'var(--lp-white)' : 'var(--lp-callout-stroke)'}
                strokeWidth={isActive ? '1.75' : '1.4'}
                className="lp-radial-callout-ring"
                opacity={isActive ? 1 : 0.9}
              />

              <text
                x={callout.labelX}
                y={callout.labelY}
                textAnchor={callout.textAnchor}
                direction="rtl"
                className="lp-radial-callout-label"
                fill={isActive ? 'var(--lp-white)' : 'var(--lp-callout-stroke)'}
                fontSize={isActive ? '15' : '14'}
                fontWeight={isActive ? '700' : '600'}
              >
                {suite.title}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default RadialRingSvg;
