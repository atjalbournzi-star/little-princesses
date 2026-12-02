// radialGeometry.js — Pure SVG C-Ring Geometry with Smooth Inward Notches & Elbowed Callouts

export const RADIAL_VIEWBOX = {
  width: 720,
  height: 560,
  cx: 415,
  cy: 280,
  innerR: 112,
  outerR: 204,
  notchDepth: 8.5,
  gapDeg: 4.5,
  elbowOffset: 26,
  horizLen: 24,
  hoverShiftPx: 8,
};

export function degToRad(deg) {
  return (deg * Math.PI) / 180;
}

export function polarToCartesian(cx, cy, radius, angleDeg) {
  const rad = degToRad(angleDeg);
  return {
    x: Number((cx + radius * Math.cos(rad)).toFixed(2)),
    y: Number((cy + radius * Math.sin(rad)).toFixed(2)),
  };
}

/**
 * Generates an SVG arc wedge path with a subtle, smoothly rounded inward notch
 * centered along the inner arc. Expects startDeg < endDeg in clockwise screen degrees.
 */
export function describeNotchedWedgePath({
  cx,
  cy,
  innerR,
  outerR,
  startDeg,
  endDeg,
  notchDepth = RADIAL_VIEWBOX.notchDepth,
  notchHalfDeg,
}) {
  const span = Math.max(8, endDeg - startDeg);
  const halfNotch = notchHalfDeg ?? Math.min(3.3, Math.max(2.1, span * 0.09));
  const shoulderHalf = halfNotch * 1.25;
  const flankHalf = halfNotch * 0.45;
  const midDeg = (startDeg + endDeg) / 2;
  const tipR = Math.max(20, innerR - notchDepth);
  const flankRadius = innerR - notchDepth * 0.52;

  const outerStart = polarToCartesian(cx, cy, outerR, startDeg);
  const outerEnd = polarToCartesian(cx, cy, outerR, endDeg);
  const innerEnd = polarToCartesian(cx, cy, innerR, endDeg);
  const shoulderR = polarToCartesian(cx, cy, innerR, midDeg + shoulderHalf);
  const notchRight = polarToCartesian(cx, cy, innerR, midDeg + halfNotch);
  const flankR = polarToCartesian(cx, cy, flankRadius, midDeg + flankHalf);
  const notchTip = polarToCartesian(cx, cy, tipR, midDeg);
  const flankL = polarToCartesian(cx, cy, flankRadius, midDeg - flankHalf);
  const notchLeft = polarToCartesian(cx, cy, innerR, midDeg - halfNotch);
  const shoulderL = polarToCartesian(cx, cy, innerR, midDeg - shoulderHalf);
  const innerStart = polarToCartesian(cx, cy, innerR, startDeg);

  const largeOuter = span > 180 ? 1 : 0;
  const largeInnerRight = endDeg - (midDeg + shoulderHalf) > 180 ? 1 : 0;
  const largeInnerLeft = midDeg - shoulderHalf - startDeg > 180 ? 1 : 0;

  return [
    `M ${outerStart.x} ${outerStart.y}`,
    `A ${outerR} ${outerR} 0 ${largeOuter} 1 ${outerEnd.x} ${outerEnd.y}`,
    `L ${innerEnd.x} ${innerEnd.y}`,
    `A ${innerR} ${innerR} 0 ${largeInnerRight} 0 ${shoulderR.x} ${shoulderR.y}`,
    `Q ${notchRight.x} ${notchRight.y} ${flankR.x} ${flankR.y}`,
    `Q ${notchTip.x} ${notchTip.y} ${flankL.x} ${flankL.y}`,
    `Q ${notchLeft.x} ${notchLeft.y} ${shoulderL.x} ${shoulderL.y}`,
    `A ${innerR} ${innerR} 0 ${largeInnerLeft} 0 ${innerStart.x} ${innerStart.y}`,
    'Z',
  ].join(' ');
}

/**
 * Generates an upper outer-arc specular highlight strip inside a wedge for 3D glass depth.
 */
export function describeWedgeSpecularPath({ cx, cy, innerR, outerR, startDeg, endDeg }) {
  const insetStart = startDeg + 1.4;
  const insetEnd = endDeg - 1.4;
  if (insetEnd <= insetStart) return '';
  const specOuterR = outerR - 2.5;
  const specInnerR = innerR + (outerR - innerR) * 0.56;
  const large = insetEnd - insetStart > 180 ? 1 : 0;

  const p1 = polarToCartesian(cx, cy, specOuterR, insetStart);
  const p2 = polarToCartesian(cx, cy, specOuterR, insetEnd);
  const p3 = polarToCartesian(cx, cy, specInnerR, insetEnd);
  const p4 = polarToCartesian(cx, cy, specInnerR, insetStart);

  return [
    `M ${p1.x} ${p1.y}`,
    `A ${specOuterR} ${specOuterR} 0 ${large} 1 ${p2.x} ${p2.y}`,
    `L ${p3.x} ${p3.y}`,
    `A ${specInnerR} ${specInnerR} 0 ${large} 0 ${p4.x} ${p4.y}`,
    'Z',
  ].join(' ');
}

function getArcSpanForCount(count) {
  if (count <= 1) return 108;
  if (count === 2) return 164;
  if (count === 3) return 216;
  return 270;
}

function computeCalloutGeometry(cx, cy, outerR, elbowOffset, horizLen, midDeg) {
  const cos = Math.cos(degToRad(midDeg));
  const dir = cos >= 0 ? 1 : -1;

  const start = polarToCartesian(cx, cy, outerR + 4, midDeg);
  const elbow = polarToCartesian(cx, cy, outerR + elbowOffset, midDeg);
  const circleX = Number((elbow.x + dir * horizLen).toFixed(2));
  const circleY = elbow.y;
  const lineEndX = Number((circleX - dir * 4.5).toFixed(2));
  const lineEndY = circleY;

  // In SVG with direction="rtl", textAnchor="start" extends LEFTWARD, "end" extends RIGHTWARD
  const labelX = Number((circleX + dir * 11).toFixed(2));
  const labelY = Number((circleY + 5).toFixed(2));
  const textAnchor = dir < 0 ? 'start' : 'end';

  return {
    x1: start.x,
    y1: start.y,
    elbowX: elbow.x,
    elbowY: elbow.y,
    x2: lineEndX,
    y2: lineEndY,
    circleX,
    circleY,
    labelX,
    labelY,
    textAnchor,
  };
}

/**
 * Computes geometry for 1..6 RBAC-visible suites arranged along an open C-Ring
 * facing right (0 deg) toward the RTL company identity panel.
 */
export function computeRadialLayout(suites = [], config = RADIAL_VIEWBOX) {
  const count = Array.isArray(suites) ? suites.length : 0;
  if (count === 0) return [];

  const {
    cx,
    cy,
    innerR,
    outerR,
    notchDepth,
    gapDeg,
    elbowOffset,
    horizLen,
    hoverShiftPx,
  } = config;
  const totalSpan = getArcSpanForCount(count);
  const usableSpan = totalSpan - Math.max(0, count - 1) * gapDeg;
  const sectorSpan = usableSpan / count;

  // Center the C-Ring around 180 deg (left side), leaving the opening facing 0 deg (right)
  const topEndDeg = 180 + totalSpan / 2;
  const iconR = innerR + (outerR - innerR) * 0.52;

  return suites.map((suite, index) => {
    const endDeg = topEndDeg - index * (sectorSpan + gapDeg);
    const startDeg = endDeg - sectorSpan;
    const midDeg = (startDeg + endDeg) / 2;
    const midRad = degToRad(midDeg);

    return {
      suite,
      index,
      startDeg,
      endDeg,
      midDeg,
      path: describeNotchedWedgePath({ cx, cy, innerR, outerR, startDeg, endDeg, notchDepth }),
      specularPath: describeWedgeSpecularPath({ cx, cy, innerR, outerR, startDeg, endDeg }),
      iconPos: polarToCartesian(cx, cy, iconR, midDeg),
      hoverOffset: {
        dx: Number((Math.cos(midRad) * hoverShiftPx).toFixed(2)),
        dy: Number((Math.sin(midRad) * hoverShiftPx).toFixed(2)),
      },
      callout: computeCalloutGeometry(cx, cy, outerR, elbowOffset, horizLen, midDeg),
    };
  });
}
