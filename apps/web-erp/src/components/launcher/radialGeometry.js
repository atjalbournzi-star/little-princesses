// radialGeometry.js — Pure SVG 360° Symmetric Crystal Orbital Ring Geometry

export const RADIAL_VIEWBOX = {
  width: 1000,
  height: 560,
  cx: 500,
  cy: 280,
  innerR: 128,
  outerR: 222,
  cornerR: 10,
  gapDeg: 5,
  elbowOffset: 34,
  railHalfWidth: 290,
  hoverShiftPx: 10,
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

function describeFullAnnulusPath(cx, cy, innerR, outerR) {
  return [
    `M ${cx + outerR} ${cy}`,
    `A ${outerR} ${outerR} 0 1 1 ${cx - outerR} ${cy}`,
    `A ${outerR} ${outerR} 0 1 1 ${cx + outerR} ${cy}`,
    `M ${cx + innerR} ${cy}`,
    `A ${innerR} ${innerR} 0 1 0 ${cx - innerR} ${cy}`,
    `A ${innerR} ${innerR} 0 1 0 ${cx + innerR} ${cy}`,
    'Z',
  ].join(' ');
}

/**
 * Generates a crystal sector path with smoothly rounded outer & inner corners.
 * Expects startDeg < endDeg in clockwise screen degrees.
 */
export function describeRoundedWedgePath({
  cx,
  cy,
  innerR,
  outerR,
  startDeg,
  endDeg,
  cornerR = RADIAL_VIEWBOX.cornerR,
}) {
  const span = endDeg - startDeg;
  if (span >= 358) return describeFullAnnulusPath(cx, cy, innerR, outerR);

  const maxArcHalf = (degToRad(span) * innerR) * 0.28;
  const cr = Math.max(3, Math.min(cornerR, (outerR - innerR) * 0.28, maxArcHalf));
  const outerInsetDeg = (cr / outerR) * (180 / Math.PI);
  const innerInsetDeg = (cr / innerR) * (180 / Math.PI);

  const oA = polarToCartesian(cx, cy, outerR, startDeg + outerInsetDeg);
  const oB = polarToCartesian(cx, cy, outerR, endDeg - outerInsetDeg);
  const oCornerEnd = polarToCartesian(cx, cy, outerR, endDeg);
  const rOutEnd = polarToCartesian(cx, cy, outerR - cr, endDeg);
  const rInEnd = polarToCartesian(cx, cy, innerR + cr, endDeg);
  const iCornerEnd = polarToCartesian(cx, cy, innerR, endDeg);
  const iB = polarToCartesian(cx, cy, innerR, endDeg - innerInsetDeg);
  const iA = polarToCartesian(cx, cy, innerR, startDeg + innerInsetDeg);
  const iCornerStart = polarToCartesian(cx, cy, innerR, startDeg);
  const rInStart = polarToCartesian(cx, cy, innerR + cr, startDeg);
  const rOutStart = polarToCartesian(cx, cy, outerR - cr, startDeg);
  const oCornerStart = polarToCartesian(cx, cy, outerR, startDeg);

  const largeOuter = endDeg - startDeg - outerInsetDeg * 2 > 180 ? 1 : 0;
  const largeInner = endDeg - startDeg - innerInsetDeg * 2 > 180 ? 1 : 0;

  return [
    `M ${oA.x} ${oA.y}`,
    `A ${outerR} ${outerR} 0 ${largeOuter} 1 ${oB.x} ${oB.y}`,
    `Q ${oCornerEnd.x} ${oCornerEnd.y} ${rOutEnd.x} ${rOutEnd.y}`,
    `L ${rInEnd.x} ${rInEnd.y}`,
    `Q ${iCornerEnd.x} ${iCornerEnd.y} ${iB.x} ${iB.y}`,
    `A ${innerR} ${innerR} 0 ${largeInner} 0 ${iA.x} ${iA.y}`,
    `Q ${iCornerStart.x} ${iCornerStart.y} ${rInStart.x} ${rInStart.y}`,
    `L ${rOutStart.x} ${rOutStart.y}`,
    `Q ${oCornerStart.x} ${oCornerStart.y} ${oA.x} ${oA.y}`,
    'Z',
  ].join(' ');
}

/**
 * Generates an upper crystal specular highlight crescent along the outer rim.
 */
export function describeWedgeSpecularPath({ cx, cy, outerR, startDeg, endDeg, cornerR = RADIAL_VIEWBOX.cornerR }) {
  const span = endDeg - startDeg;
  const sDeg = span >= 358 ? -145 : startDeg + (cornerR / outerR) * (180 / Math.PI) + 1.2;
  const eDeg = span >= 358 ? -35 : endDeg - (cornerR / outerR) * (180 / Math.PI) - 1.2;
  if (eDeg <= sDeg + 2) return '';

  const specOuterR = outerR - 2;
  const specInnerR = outerR - 14;
  const large = eDeg - sDeg > 180 ? 1 : 0;

  const p1 = polarToCartesian(cx, cy, specOuterR, sDeg);
  const p2 = polarToCartesian(cx, cy, specOuterR, eDeg);
  const p3 = polarToCartesian(cx, cy, specInnerR, eDeg);
  const p4 = polarToCartesian(cx, cy, specInnerR, sDeg);

  return [
    `M ${p1.x} ${p1.y}`,
    `A ${specOuterR} ${specOuterR} 0 ${large} 1 ${p2.x} ${p2.y}`,
    `L ${p3.x} ${p3.y}`,
    `A ${specInnerR} ${specInnerR} 0 ${large} 0 ${p4.x} ${p4.y}`,
    'Z',
  ].join(' ');
}

function computeCalloutGeometry(cx, cy, outerR, elbowOffset, railHalfWidth, midDeg) {
  const cos = Math.cos(degToRad(midDeg));
  const start = polarToCartesian(cx, cy, outerR + 5, midDeg);

  if (Math.abs(cos) < 0.12) {
    const elbow = polarToCartesian(cx, cy, outerR + 24, midDeg);
    const circleX = elbow.x;
    const circleY = Number((elbow.y + 4).toFixed(2));
    return {
      x1: start.x,
      y1: start.y,
      elbowX: elbow.x,
      elbowY: elbow.y,
      x2: circleX,
      y2: Number((circleY - 4).toFixed(2)),
      circleX,
      circleY,
      labelX: circleX,
      labelY: Number((circleY + 20).toFixed(2)),
      textAnchor: 'middle',
    };
  }

  const dir = cos >= 0 ? 1 : -1;
  const elbow = polarToCartesian(cx, cy, outerR + elbowOffset, midDeg);
  const circleX = Number((cx + dir * railHalfWidth).toFixed(2));
  const circleY = elbow.y;
  const lineEndX = Number((circleX - dir * 4).toFixed(2));
  const labelX = Number((circleX + dir * 12).toFixed(2));
  const labelY = Number((circleY + 5).toFixed(2));
  const textAnchor = dir < 0 ? 'start' : 'end';

  return {
    x1: start.x,
    y1: start.y,
    elbowX: elbow.x,
    elbowY: elbow.y,
    x2: lineEndX,
    y2: circleY,
    circleX,
    circleY,
    labelX,
    labelY,
    textAnchor,
  };
}

/**
 * Computes symmetric 360° orbital geometry for 1..6 RBAC-visible suites.
 * With 6 suites, distributes 3 symmetrically on the right (-60°, 0°, +60°)
 * and 3 symmetrically on the left (+120°, 180°, -120°).
 */
export function computeRadialLayout(suites = [], config = RADIAL_VIEWBOX) {
  const count = Array.isArray(suites) ? suites.length : 0;
  if (count === 0) return [];

  const { cx, cy, innerR, outerR, cornerR, gapDeg, elbowOffset, railHalfWidth, hoverShiftPx } = config;
  const slotDeg = 360 / count;
  const effectiveGap = count === 1 ? 0 : gapDeg;
  const sectorSpan = slotDeg - effectiveGap;
  const startOffset = count === 1 ? -180 : -90 + effectiveGap / 2;
  const iconR = (innerR + outerR) / 2;

  return suites.map((suite, index) => {
    const startDeg = startOffset + index * slotDeg;
    const endDeg = startDeg + sectorSpan;
    const midDeg = (startDeg + endDeg) / 2;
    const midRad = degToRad(midDeg);

    return {
      suite,
      index,
      startDeg,
      endDeg,
      midDeg,
      path: describeRoundedWedgePath({ cx, cy, innerR, outerR, startDeg, endDeg, cornerR }),
      specularPath: describeWedgeSpecularPath({ cx, cy, outerR, startDeg, endDeg, cornerR }),
      iconPos: polarToCartesian(cx, cy, iconR, midDeg),
      hoverOffset: {
        dx: count === 1 ? 0 : Number((Math.cos(midRad) * hoverShiftPx).toFixed(2)),
        dy: count === 1 ? 0 : Number((Math.sin(midRad) * hoverShiftPx).toFixed(2)),
      },
      callout: computeCalloutGeometry(cx, cy, outerR, elbowOffset, railHalfWidth, midDeg),
    };
  });
}
