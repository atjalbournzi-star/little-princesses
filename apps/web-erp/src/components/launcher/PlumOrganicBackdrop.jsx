// PlumOrganicBackdrop.jsx — Shared Plum Organic Waves SVG Backdrop for Radial Hub & Suite Portals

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
    </svg>
  );
}

export default PlumOrganicBackdrop;
