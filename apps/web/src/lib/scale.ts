export const DEMO_WIDTH = 2400;
export const DEMO_HEIGHT = 1800;
export const DEMO_PX_PER_FOOT = 48;

export function feetPerPdfUnitFromCalibration(
  a: { x: number; y: number },
  b: { x: number; y: number },
  knownFeet: number,
): number {
  const dist = Math.hypot(b.x - a.x, b.y - a.y);
  if (dist === 0) throw new Error("calibration points are the same pixel");
  if (knownFeet <= 0) throw new Error("known distance must be > 0");
  return knownFeet / dist;
}

export function disagreementRatio(knownFeet: number, verifyFeet: number): number {
  if (knownFeet === 0) return Infinity;
  return Math.abs(verifyFeet - knownFeet) / knownFeet;
}
