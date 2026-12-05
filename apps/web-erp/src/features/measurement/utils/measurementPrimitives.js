// src/features/measurement/utils/measurementPrimitives.js
// Pure leaf primitives shared across homography, geometry, validation & real-world engines
// Architecture Standard: Strictly <= 220 lines, zero internal dependencies

export const COORD_SYSTEMS = {
  IMAGE_PIXEL: 'image_pixel',
  UNDISTORTED_IMAGE: 'undistorted_image',
  CALIBRATED_PLANE_MM: 'calibrated_plane_mm',
  GARMENT_MEASUREMENT_MM: 'garment_measurement_mm',
  DISPLAY_CANVAS: 'display_canvas'
};

export const QUALITY_GRADES = {
  VALIDATED: 'measured_validated',
  LIMITED: 'limited_confidence',
  ESTIMATED: 'estimated',
  MANUAL: 'manual_measurement',
  UNAVAILABLE: 'unavailable'
};

export function applyHomographyPoint(H, pt) {
  if (!H || !pt) return null;
  var denom = H[2][0] * pt.x + H[2][1] * pt.y + H[2][2];
  if (Math.abs(denom) < 1e-9) return null;
  var X = (H[0][0] * pt.x + H[0][1] * pt.y + H[0][2]) / denom;
  var Y = (H[1][0] * pt.x + H[1][1] * pt.y + H[1][2]) / denom;
  return Number.isFinite(X) && Number.isFinite(Y) ? { x: X, y: Y } : null;
}

export function pixelToCalibratedMm(pt, H_imgToWorld, cameraEngine) {
  if (!pt || !H_imgToWorld) return null;
  var undist = pt;
  if (cameraEngine && typeof cameraEngine.undistortPoint === 'function') {
    undist = cameraEngine.undistortPoint(pt);
  }
  var world = applyHomographyPoint(H_imgToWorld, undist);
  if (!world || !Number.isFinite(world.x) || !Number.isFinite(world.y)) return null;
  return { x: Number(world.x.toFixed(2)), y: Number(world.y.toFixed(2)), system: COORD_SYSTEMS.CALIBRATED_PLANE_MM };
}

export function calibratedMmToPixel(worldPt, H_worldToImg, cameraEngine) {
  if (!worldPt || !H_worldToImg) return null;
  var imgPt = applyHomographyPoint(H_worldToImg, worldPt);
  if (!imgPt || !Number.isFinite(imgPt.x) || !Number.isFinite(imgPt.y)) return null;
  if (cameraEngine && typeof cameraEngine.distortPoint === 'function') {
    imgPt = cameraEngine.distortPoint(imgPt);
  }
  return { x: Number(imgPt.x.toFixed(2)), y: Number(imgPt.y.toFixed(2)), system: COORD_SYSTEMS.IMAGE_PIXEL };
}

export const MeasurementPrimitives = {
  COORD_SYSTEMS,
  QUALITY_GRADES,
  applyHomographyPoint,
  pixelToCalibratedMm,
  calibratedMmToPixel
};

export default MeasurementPrimitives;
