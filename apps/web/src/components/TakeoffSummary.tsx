import { aggregate, blanketRolls, runLengthFeet, sizeLabel, sqft } from "../lib/takeoff-calculator";
import type { JobConfig, MarkerItem, PageScale, TraceItem } from "../lib/types";
import { MARKER_LABELS, assertNever } from "../lib/types";
import type { MarkerKind } from "../lib/types";

interface Props {
  items: TraceItem[];
  markers: MarkerItem[];
  scale: PageScale | null;
  allowanceIn: number;
  job: JobConfig;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onChangeLength: (id: string, feet: number | undefined) => void;
  onDelete: (id: string) => void;
  onExport: () => void;
  exporting: boolean;
}

const MARKER_ORDER: MarkerKind[] = [
  "diffuser",
  "drain",
  "cassette",
  "outdoor_unit_ajac",
  "condensate_drain",
  "grease_wrap",
];

export function TakeoffSummary(props: Props) {
  const feetPer = props.scale?.feetPerPdfUnit ?? null;
  const totals = aggregate(props.items, feetPer, props.allowanceIn);
  const { rolls, wasteSqft } = blanketRolls(totals.totalSqftBlanket, props.job.rollSqft);
  const pricePerRoll =
    props.job.adhesivePrices[props.job.adhesive] +
    props.job.travelPerRollHour * props.job.travelHours;
  const hasRates = props.job.adhesivePrices[props.job.adhesive] > 0;
  const blanketCost = hasRates ? rolls * pricePerRoll : null;
  const boardCost =
    props.job.boardPerSqft > 0 ? totals.totalSqftBoard * props.job.boardPerSqft : null;

  const counts: Record<string, number> = {};
  for (const m of props.markers) {
    counts[m.kind] = (counts[m.kind] ?? 0) + m.quantity;
  }

  return (
    <aside className="summary">
      <header>Live totals</header>
      <dl className="totals">
        <div>
          <dt>Rect SQFT (blanket)</dt>
          <dd>{fmt(totals.rectSqftBlanket)}</dd>
        </div>
        <div>
          <dt>Round SQFT (blanket)</dt>
          <dd>{fmt(totals.roundSqftBlanket)}</dd>
        </div>
        <div className="grand">
          <dt>TOTAL SQFT blanket</dt>
          <dd>{fmt(totals.totalSqftBlanket)}</dd>
        </div>
        <div>
          <dt>Rolls @ {props.job.rollSqft} SF</dt>
          <dd>
            {rolls}
            <span className="muted"> waste {fmt(wasteSqft)}</span>
          </dd>
        </div>
        <div>
          <dt>Blanket $</dt>
          <dd>{blanketCost == null ? "set rates →" : money(blanketCost)}</dd>
        </div>
        <div className="grand">
          <dt>TOTAL SQFT board</dt>
          <dd>{fmt(totals.totalSqftBoard)}</dd>
        </div>
        <div>
          <dt>Board $</dt>
          <dd>{boardCost == null ? "set $/SF →" : money(boardCost)}</dd>
        </div>
      </dl>

      <header>CALC1 / calc2 buckets</header>
      <table className="buckets">
        <thead>
          <tr>
            <th>Path</th>
            <th>Shape</th>
            <th>Col</th>
            <th>LF</th>
            <th>SQFT</th>
          </tr>
        </thead>
        <tbody>
          {totals.buckets.length === 0 ? (
            <tr>
              <td colSpan={5} className="muted">
                No runs yet.
              </td>
            </tr>
          ) : (
            totals.buckets.map((b) => (
              <tr key={`${b.materialPath}-${b.shape}-${b.columnIn}`}>
                <td>{b.materialPath}</td>
                <td>{b.shape}</td>
                <td>{b.columnIn}"</td>
                <td>{fmt(b.linearFeet)}</td>
                <td>{fmt(b.sqft)}</td>
              </tr>
            ))
          )}
        </tbody>
      </table>

      <header>Accessories</header>
      <ul className="acc-list">
        {MARKER_ORDER.map((kind) => (
          <li key={kind}>
            <span>{labelFor(kind)}</span>
            <strong>{counts[kind] ?? 0}</strong>
          </li>
        ))}
      </ul>

      <header>Runs</header>
      <ul className="run-list">
        {props.items.map((it) => {
          const lf = runLengthFeet(it, feetPer);
          const area = sqft(it.size, lf, props.allowanceIn);
          return (
            <li
              key={it.id}
              className={it.id === props.selectedId ? "selected" : ""}
              onClick={() => props.onSelect(it.id)}
            >
              <div className="run-head">
                <strong>{sizeLabel(it.size)}</strong>
                <span className="pill">{it.materialPath}</span>
              </div>
              <label>
                LF
                <input
                  type="number"
                  min={0}
                  step="0.1"
                  value={Number.isFinite(lf) ? Number(lf.toFixed(2)) : 0}
                  onChange={(e) => {
                    const v = e.target.value;
                    if (v === "") {
                      props.onChangeLength(it.id, undefined);
                      return;
                    }
                    props.onChangeLength(it.id, Number(v));
                  }}
                  onClick={(e) => e.stopPropagation()}
                />
              </label>
              <span className="muted">{fmt(area)} SQFT</span>
              <button
                type="button"
                className="link danger"
                onClick={(e) => {
                  e.stopPropagation();
                  props.onDelete(it.id);
                }}
              >
                Delete
              </button>
            </li>
          );
        })}
      </ul>

      <button
        type="button"
        className="primary export"
        onClick={props.onExport}
        disabled={props.exporting}
      >
        {props.exporting ? "Exporting…" : "Export Excel (CALC1 / calc2)"}
      </button>
    </aside>
  );
}

function fmt(n: number) {
  return n.toLocaleString(undefined, { maximumFractionDigits: 1 });
}

function money(n: number) {
  return n.toLocaleString(undefined, { style: "currency", currency: "USD" });
}

function labelFor(kind: MarkerKind): string {
  switch (kind) {
    case "diffuser":
    case "drain":
    case "cassette":
    case "outdoor_unit_ajac":
    case "condensate_drain":
    case "grease_wrap":
      return MARKER_LABELS[kind];
    default:
      return assertNever(kind);
  }
}
