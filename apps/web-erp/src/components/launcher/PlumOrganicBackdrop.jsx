// PlumOrganicBackdrop.jsx — Shared Rich Plum Organic Backdrop with Subtle Orbital Rings

import React from 'react';

export function PlumOrganicBackdrop() {
  return (
    <svg
      className="pointer-events-none absolute inset-0 w-full h-full"
      style={{ zIndex: 0 }}
      viewBox="0 0 1440 900"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <path
        d="M-80,-40 C260,120 420,-60 760,95 C1060,230 1240,60 1520,160 L1520,-60 L-80,-60 Z"
        fill="var(--lp-plum-blob-dark)"
        opacity="0.62"
      />
      <path
        d="M-120,660 C180,520 480,760 820,610 C1100,485 1300,660 1560,570 L1560,960 L-120,960 Z"
        fill="var(--lp-plum-blob-light)"
        opacity="0.42"
      />
      <ellipse
        cx="260"
        cy="340"
        rx="320"
        ry="240"
        fill="var(--lp-plum-blob-light)"
        opacity="0.22"
      />
      <ellipse
        cx="1180"
        cy="740"
        rx="380"
        ry="220"
        fill="var(--lp-plum-blob-dark)"
        opacity="0.48"
      />

      {/* Ultra-Delicate Geometric Orbital Rings */}
      <g fill="none" strokeWidth="1">
        <circle cx="720" cy="450" r="290" stroke="var(--lp-orbital-ring-stroke)" />
        <circle
          cx="720"
          cy="450"
          r="395"
          stroke="var(--lp-orbital-ring-accent)"
          strokeDasharray="4 10"
        />
        <circle cx="720" cy="450" r="510" stroke="var(--lp-orbital-ring-stroke)" />
        <circle cx="720" cy="450" r="640" stroke="var(--lp-orbital-ring-stroke)" />
      </g>
    </svg>
  );
}

export default PlumOrganicBackdrop;
