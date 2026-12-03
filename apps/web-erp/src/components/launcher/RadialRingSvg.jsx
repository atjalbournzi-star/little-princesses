// RadialRingSvg.jsx — Interactive 1..6 Sector 360° Crystal Orbital Ring with Callouts

import React, { useMemo } from 'react';
import { RADIAL_VIEWBOX, computeRadialLayout } from './radialGeometry.js';
import { Glass3DSuiteSvgGlyph } from './Glass3DSuiteIcons.jsx';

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

  const { width, height, cx, cy, innerR, outerR } = RADIAL_VIEWBOX;

  return (
    <div className="relative w-full h-full flex items-center justify-center select-none">
      <div
        className="lp-radial-ring-halo pointer-events-none absolute w-[68%] aspect-square rounded-full"
        aria-hidden="true"
      />
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="relative z-10 w-full h-full overflow-visible"
        role="group"
        aria-label="أجنحة النظام الدائرية"
      >
        <defs>
          <linearGradient id="lp-crystal-sector-grad" x1="15%" y1="0%" x2="85%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-crystal-sector-top)" />
            <stop offset="50%" stopColor="var(--lp-crystal-sector-mid)" />
            <stop offset="100%" stopColor="var(--lp-crystal-sector-bottom)" />
          </linearGradient>

          <linearGradient id="lp-crystal-hover-grad" x1="15%" y1="0%" x2="85%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-crystal-hover-top)" />
            <stop offset="50%" stopColor="var(--lp-crystal-hover-mid)" />
            <stop offset="100%" stopColor="var(--lp-crystal-hover-bottom)" />
          </linearGradient>

          <linearGradient id="lp-crystal-specular-grad" x1="15%" y1="0%" x2="75%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-crystal-specular-start)" />
            <stop offset="52%" stopColor="var(--lp-crystal-specular-mid)" />
            <stop offset="100%" stopColor="var(--lp-crystal-specular-end)" />
          </linearGradient>
          <linearGradient id="lp-rim-bevel-idle" x1="12%" y1="8%" x2="88%" y2="92%">
            <stop offset="0%" stopColor="rgba(255,252,250,0.74)" />
            <stop offset="38%" stopColor="rgba(246,216,180,0.32)" />
            <stop offset="72%" stopColor="rgba(255,255,255,0.08)" />
            <stop offset="100%" stopColor="rgba(244,185,224,0.34)" />
          </linearGradient>
          <linearGradient id="lp-rim-bevel-active" x1="10%" y1="6%" x2="90%" y2="94%">
            <stop offset="0%" stopColor="rgba(255,255,255,0.98)" />
            <stop offset="42%" stopColor="rgba(246,216,180,0.88)" />
            <stop offset="76%" stopColor="rgba(255,204,236,0.52)" />
            <stop offset="100%" stopColor="rgba(255,244,230,0.84)" />
          </linearGradient>
        </defs>

        {/* Subtle Concentric Orbital Guide Circles */}
        <g className="pointer-events-none" fill="none" aria-hidden="true">
          <circle
            cx={cx}
            cy={cy}
            r={innerR - 9}
            stroke="var(--lp-orbital-track-stroke)"
            strokeWidth="0.9"
          />
          <circle
            cx={cx}
            cy={cy}
            r={outerR + 12}
            stroke="var(--lp-orbital-track-stroke)"
            strokeWidth="0.9"
            strokeDasharray="3 8"
          />
        </g>

        {sectors.map(({ suite, path, specularPath, iconPos, hoverOffset, callout }) => {
          const isActive = activeSuiteId === suite.id;
          const hasActive = Boolean(activeSuiteId);
          const transformStyle = isActive
            ? `translate(${hoverOffset.dx}px, ${hoverOffset.dy}px)`
            : 'translate(0px, 0px)';

          return (
            <g
              key={suite.id}
              data-active={isActive ? 'true' : 'false'}
              data-testid={`radial-sector-${suite.id}`}
              className="lp-radial-wedge-group"
              style={{
                transform: transformStyle,
                opacity: isActive || !hasActive ? 1 : 0.86,
              }}
              tabIndex={0}
              role="button"
              aria-label={`${suite.title} (${suite.screens.length} شاشات)`}
              aria-pressed={isActive}
              onMouseEnter={() => onHoverSuite(suite.id)}
              onMouseLeave={() => onHoverSuite(null)}
              onFocus={() => onHoverSuite(suite.id)}
              onBlur={() => onHoverSuite(null)}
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
                fill={isActive ? 'url(#lp-crystal-hover-grad)' : 'url(#lp-crystal-sector-grad)'}
                stroke={isActive ? 'url(#lp-rim-bevel-active)' : 'url(#lp-rim-bevel-idle)'}
                strokeWidth={isActive ? '1.65' : '1.15'}
              />

              {specularPath && (
                <path
                  d={specularPath}
                  fill="url(#lp-crystal-specular-grad)"
                  className="pointer-events-none"
                />
              )}

              <Glass3DSuiteSvgGlyph
                iconKey={suite.iconKey}
                x={iconPos.x}
                y={iconPos.y}
                size={34}
              />

              <polyline
                points={`${callout.x1},${callout.y1} ${callout.elbowX},${callout.elbowY} ${callout.x2},${callout.y2}`}
                fill="none"
                className="lp-radial-callout-line"
                stroke={isActive ? 'var(--lp-callout-active-stroke)' : 'var(--lp-callout-idle-stroke)'}
                strokeWidth={isActive ? '1.9' : '1.15'}
                strokeLinecap="round"
                strokeLinejoin="round"
              />

              <circle
                cx={callout.circleX}
                cy={callout.circleY}
                r="3.5"
                fill="none"
                stroke={isActive ? 'var(--lp-callout-active-stroke)' : 'var(--lp-callout-idle-stroke)'}
                strokeWidth={isActive ? '1.8' : '1.25'}
                className="lp-radial-callout-ring"
              />

              <text
                x={callout.labelX}
                y={callout.labelY}
                textAnchor={callout.textAnchor}
                direction="rtl"
                className="lp-radial-callout-label"
                fill={isActive ? 'var(--lp-white)' : 'var(--lp-callout-text-idle)'}
                fontSize={isActive ? '15.5' : '14.5'}
                fontWeight={isActive ? '800' : '600'}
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
