/**
 * HVAC insulation takeoff math. Mirrors packages/core/giai_core/geometry.py
 * and takeoff.py so the canvas can price a run the moment it closes.
 *
 * Rectangular: SQFT/LF = (2*(W+H) + allowance) / 12
 * Round:       SQFT/LF = (π*D + allowance) / 12
 */
import type { DuctSize, MaterialPath, Shape, TraceItem } from "./types";
import { assertNever } from "./types";

export const DEFAULT_ALLOWANCE_IN = 11.0;
export const LEGACY_ALLOWANCE_IN = 10.2;

export const RECT_COLUMNS_CALC1: readonly number[] = Array.from(
  { length: 27 },
  (_, i) => 20 + i * 2,
);
export const RECT_COLUMNS_CALC2: readonly number[] = [
  ...RECT_COLUMNS_CALC1,
  74,
  78,
  80,
  144,
];
export const ROUND_COLUMNS_CALC1: readonly number[] = [8, 10, 12, 14, 16, 18, 22];
export const ROUND_COLUMNS_CALC2: readonly number[] = [8, 10, 12, 14, 16];

const RECT_RE =
  /^\s*(\d+(?:\.\d+)?)\s*["']?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*["']?(?:\s+(.+))?\s*$/;
const ROUND_RE =
  /^\s*(\d+(?:\.\d+)?)\s*["']?\s*(?:RD|RND|ROUND)\b(?:\s+(.+))?\s*$/i;
const ROUND_LOOSE_RE =
  /^\s*(\d+(?:\.\d+)?)\s*["']?\s+([\s\S]*\b(?:RD|RND|ROUND)\b[\s\S]*)$/i;

export function parseTag(tag: string): DuctSize {
  const raw = tag.trim();
  if (!raw) throw new Error("empty duct tag");

  const rect = raw.match(RECT_RE);
  if (rect) {
    return {
      shape: "RECT",
      widthIn: Number(rect[1]),
      heightIn: Number(rect[2]),
      systemType: systemFromRest(rect[3]),
      rawTag: raw,
    };
  }
  const round = raw.match(ROUND_RE) ?? raw.match(ROUND_LOOSE_RE);
  if (round) {
    return {
      shape: "ROUND",
      diameterIn: Number(round[1]),
      systemType: systemFromRest(round[2]),
      rawTag: raw,
    };
  }
  throw new Error(`unrecognized duct tag: ${tag}`);
}

export function sizeLabel(size: DuctSize): string {
  if (size.shape === "RECT") {
    return `${fmtIn(size.widthIn ?? 0)}x${fmtIn(size.heightIn ?? 0)}`;
  }
  if (size.shape === "ROUND") {
    return `${fmtIn(size.diameterIn ?? 0)}" RD`;
  }
  return assertNever(size.shape);
}

export function perimeterIn(size: DuctSize): number {
  if (size.shape === "RECT") {
    return 2 * (size.widthIn ?? 0) * 1 + 2 * (size.heightIn ?? 0);
  }
  if (size.shape === "ROUND") {
    return Math.PI * (size.diameterIn ?? 0);
  }
  return assertNever(size.shape);
}

export function sqftPerLf(
  size: DuctSize,
  allowanceIn: number = DEFAULT_ALLOWANCE_IN,
): number {
  if (allowanceIn < 0) throw new Error("allowance_in must be >= 0");
  return (perimeterIn(size) + allowanceIn) / 12;
}

export function sqft(
  size: DuctSize,
  linearFeet: number,
  allowanceIn: number = DEFAULT_ALLOWANCE_IN,
  wasteMultiplier = 0,
): number {
  if (linearFeet < 0) throw new Error("linear_feet must be >= 0");
  return sqftPerLf(size, allowanceIn) * linearFeet * (1 + wasteMultiplier);
}

export function nearestColumn(value: number, columns: readonly number[]): number {
  if (columns.length === 0) throw new Error("columns must be non-empty");
  return columns.reduce((best, c) => {
    const dBest = Math.abs(best - value);
    const d = Math.abs(c - value);
    if (d < dBest) return c;
    if (d === dBest) return Math.min(best, c);
    return best;
  });
}

export function columnFor(
  size: DuctSize,
  materialPath: MaterialPath,
): number {
  if (size.shape === "RECT") {
    const cols =
      materialPath === "board" ? RECT_COLUMNS_CALC2 : RECT_COLUMNS_CALC1;
    return nearestColumn((size.widthIn ?? 0) + (size.heightIn ?? 0), cols);
  }
  if (size.shape === "ROUND") {
    const cols =
      materialPath === "board" ? ROUND_COLUMNS_CALC2 : ROUND_COLUMNS_CALC1;
    return nearestColumn(size.diameterIn ?? 0, cols);
  }
  return assertNever(size.shape);
}

export function polylineLengthPdf(points: readonly { x: number; y: number }[]): number {
  let d = 0;
  for (let i = 1; i < points.length; i++) {
    d += Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y);
  }
  return d;
}

export function runLengthFeet(
  item: TraceItem,
  feetPerPdfUnit: number | null,
): number {
  if (item.lengthOverrideFt != null) return item.lengthOverrideFt;
  if (feetPerPdfUnit == null) return 0;
  return polylineLengthPdf(item.points) * feetPerPdfUnit;
}

export interface Bucket {
  materialPath: MaterialPath;
  shape: Shape;
  columnIn: number;
  linearFeet: number;
  sqft: number;
  itemCount: number;
}

export interface TakeoffTotals {
  rectSqftBlanket: number;
  roundSqftBlanket: number;
  totalSqftBlanket: number;
  rectSqftBoard: number;
  roundSqftBoard: number;
  totalSqftBoard: number;
  buckets: Bucket[];
}

export function aggregate(
  items: readonly TraceItem[],
  feetPerPdfUnit: number | null,
  allowanceIn: number = DEFAULT_ALLOWANCE_IN,
): TakeoffTotals {
  const map = new Map<string, Bucket>();
  let rectSqftBlanket = 0;
  let roundSqftBlanket = 0;
  let rectSqftBoard = 0;
  let roundSqftBoard = 0;

  for (const item of items) {
    const lf = runLengthFeet(item, feetPerPdfUnit);
    const area = sqft(item.size, lf, allowanceIn);
    if (item.materialPath === "blanket") {
      if (item.size.shape === "RECT") rectSqftBlanket += area;
      else roundSqftBlanket += area;
    } else if (item.materialPath === "board") {
      if (item.size.shape === "RECT") rectSqftBoard += area;
      else roundSqftBoard += area;
    } else {
      assertNever(item.materialPath);
    }
    const key = `${item.materialPath}:${item.size.shape}:${columnFor(item.size, item.materialPath)}`;
    const existing = map.get(key);
    if (existing) {
      existing.linearFeet += lf;
      existing.sqft += area;
      existing.itemCount += 1;
    } else {
      map.set(key, {
        materialPath: item.materialPath,
        shape: item.size.shape,
        columnIn: columnFor(item.size, item.materialPath),
        linearFeet: lf,
        sqft: area,
        itemCount: 1,
      });
    }
  }

  return {
    rectSqftBlanket,
    roundSqftBlanket,
    totalSqftBlanket: rectSqftBlanket + roundSqftBlanket,
    rectSqftBoard,
    roundSqftBoard,
    totalSqftBoard: rectSqftBoard + roundSqftBoard,
    buckets: [...map.values()].sort((a, b) => {
      if (a.materialPath !== b.materialPath) {
        return a.materialPath.localeCompare(b.materialPath);
      }
      if (a.shape !== b.shape) return a.shape.localeCompare(b.shape);
      return a.columnIn - b.columnIn;
    }),
  };
}

export function blanketRolls(sqftTotal: number, rollSqft: number): {
  rolls: number;
  wasteSqft: number;
} {
  if (rollSqft <= 0) throw new Error("rollSqft must be > 0");
  if (sqftTotal === 0) return { rolls: 0, wasteSqft: 0 };
  const rolls = Math.ceil(sqftTotal / rollSqft);
  return { rolls, wasteSqft: rolls * rollSqft - sqftTotal };
}

function systemFromRest(rest: string | undefined): string | null {
  if (!rest) return null;
  const cleaned = rest.replace(/\b(?:RD|RND|ROUND)\b/gi, "").trim().replace(/^[-/,]+|[-/,]+$/g, "");
  return cleaned ? cleaned.toLowerCase() : null;
}

function fmtIn(value: number): string {
  return Number.isInteger(value) ? String(value) : String(value);
}
