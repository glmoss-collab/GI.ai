export type Shape = "RECT" | "ROUND";
export type MaterialPath = "blanket" | "board";
export type Tool = "pan" | "calibrate" | "trace" | "marker";
export type Adhesive = "fsk_tape" | "wire_banding" | "mastic";
export type MarkerKind =
  | "diffuser"
  | "drain"
  | "outdoor_unit_ajac"
  | "grease_wrap"
  | "cassette"
  | "condensate_drain";

export interface Point {
  x: number;
  y: number;
}

export interface DuctSize {
  shape: Shape;
  widthIn?: number;
  heightIn?: number;
  diameterIn?: number;
  systemType?: string | null;
  rawTag: string;
}

export interface TraceItem {
  id: string;
  points: Point[];
  size: DuctSize;
  materialPath: MaterialPath;
  lengthOverrideFt?: number;
  pageNo: number;
}

export interface MarkerItem {
  id: string;
  kind: MarkerKind;
  point: Point;
  pageNo: number;
  quantity: number;
}

export interface PageScale {
  feetPerPdfUnit: number;
  points: [Point, Point];
  knownFeet: number;
}

export interface JobConfig {
  name: string;
  location: string;
  contractor: string;
  estimator: string;
  date: string;
  adhesive: Adhesive;
  travelHours: number;
  boardPerSqft: number;
  adhesivePrices: Record<Adhesive, number>;
  rollSqft: number;
  travelPerRollHour: number;
}

export interface PaletteEntry {
  tag: string;
  shortcut?: string;
}

export function assertNever(value: never): never {
  throw new Error(`unhandled variant: ${String(value)}`);
}

export const MARKER_LABELS: Record<MarkerKind, string> = {
  diffuser: "Diffuser",
  drain: "Drain (unverified $)",
  outdoor_unit_ajac: "Outdoor AJAC",
  grease_wrap: "Grease wrap",
  cassette: "Cassette (unverified $)",
  condensate_drain: "Unit + 30ft CD",
};
