// RadialRingSvg.jsx — Interactive 1..6 Sector 3D Translucent Glass C-Ring with Callouts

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

  return (
    <div className="relative w-full flex items-center justify-center select-none">
      <div
        className="lp-radial-ring-halo pointer-events-none absolute w-[460px] h-[460px] sm:w-[560px] sm:h-[560px] rounded-full"
        aria-hidden="true"
      />
      <svg
        viewBox={`0 0 ${RADIAL_VIEWBOX.width} ${RADIAL_VIEWBOX.height}`}
        className="relative z-10 w-full max-w-[580px] lg:w-[565px] xl:w-[610px] h-auto overflow-visible"
        role="group"
        aria-label="أجنحة النظام الدائرية"
      >
        <defs>
          <linearGradient id="lp-wedge-glass-grad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-wedge-glass-top)" />
            <stop offset="52%" stopColor="var(--lp-wedge-glass-mid)" />
            <stop offset="100%" stopColor="var(--lp-wedge-glass-bottom)" />
          </linearGradient>

          <linearGradient id="lp-wedge-hover-grad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-wedge-hover-top)" />
            <stop offset="52%" stopColor="var(--lp-wedge-hover-mid)" />
            <stop offset="100%" stopColor="var(--lp-wedge-hover-bottom)" />
          </linearGradient>

          <linearGradient id="lp-wedge-specular-grad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="var(--lp-wedge-specular-start)" />
            <stop offset="55%" stopColor="var(--lp-wedge-specular-mid)" />
            <stop offset="100%" stopColor="var(--lp-wedge-specular-end)" />
          </linearGradient>
        </defs>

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
              className="lp-radial-wedge-group"
              style={{
                transform: transformStyle,
                opacity: isActive || !hasActive ? 1 : 0.84,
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
                fill={isActive ? 'url(#lp-wedge-hover-grad)' : 'url(#lp-wedge-glass-grad)'}
                stroke={isActive ? 'var(--lp-wedge-active-stroke)' : 'var(--lp-wedge-rim-stroke)'}
                strokeWidth={isActive ? '1.8' : '1.15'}
              />

              {specularPath && (
                <path
                  d={specularPath}
                  fill="url(#lp-wedge-specular-grad)"
                  className="pointer-events-none"
                />
              )}

              <Glass3DSuiteSvgGlyph
                iconKey={suite.iconKey}
                x={iconPos.x}
                y={iconPos.y}
                size={40}
              />

              <polyline
                points={`${callout.x1},${callout.y1} ${callout.elbowX},${callout.elbowY} ${callout.x2},${callout.y2}`}
                fill="none"
                className="lp-radial-callout-line"
                stroke={isActive ? 'var(--lp-white)' : 'var(--lp-callout-stroke)'}
                strokeWidth={isActive ? '2.1' : '1.3'}
                strokeLinecap="round"
                strokeLinejoin="round"
                opacity={isActive ? 1 : 0.85}
              />

              <circle
                cx={callout.circleX}
                cy={callout.circleY}
                r={isActive ? '4.5' : '4'}
                fill="none"
                stroke={isActive ? 'var(--lp-white)' : 'var(--lp-callout-stroke)'}
                strokeWidth={isActive ? '2' : '1.4'}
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
                fontSize={isActive ? '15.5' : '14'}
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
