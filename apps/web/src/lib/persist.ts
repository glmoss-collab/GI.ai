import type { JobConfig, MarkerItem, PageScale, TraceItem } from "./types";

const KEY = "giai.takeoff.v1";

export interface PersistedTakeoff {
  job: JobConfig;
  items: TraceItem[];
  markers: MarkerItem[];
  scale: PageScale | null;
  activeTag: string;
  projectId: string | null;
}

export function loadPersisted(): PersistedTakeoff | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    return JSON.parse(raw) as PersistedTakeoff;
  } catch {
    return null;
  }
}

export function savePersisted(state: PersistedTakeoff): void {
  localStorage.setItem(KEY, JSON.stringify(state));
}

export const EMPTY_JOB: JobConfig = {
  name: "",
  location: "",
  contractor: "",
  estimator: "",
  date: new Date().toISOString().slice(0, 10),
  adhesive: "fsk_tape",
  travelHours: 0,
  boardPerSqft: 0,
  adhesivePrices: {
    fsk_tape: 0,
    wire_banding: 0,
    mastic: 0,
  },
  rollSqft: 300,
  travelPerRollHour: 100,
};
