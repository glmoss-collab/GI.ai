import type { MarkerKind, Tool } from "../lib/types";
import { MARKER_LABELS, assertNever } from "../lib/types";

interface Props {
  tool: Tool;
  onTool: (t: Tool) => void;
  markerKind: MarkerKind;
  onMarkerKind: (k: MarkerKind) => void;
  onPdf: (file: File | null) => void;
  pageNo: number;
  pageCount: number;
  onPageNo: (n: number) => void;
  onUndo: () => void;
  onRedo: () => void;
  canUndo: boolean;
  canRedo: boolean;
}

const TOOLS: Tool[] = ["calibrate", "trace", "marker", "pan"];
const MARKERS: MarkerKind[] = [
  "diffuser",
  "drain",
  "cassette",
  "outdoor_unit_ajac",
  "condensate_drain",
  "grease_wrap",
];

export function Toolbar(props: Props) {
  return (
    <div className="topbar">
      <div className="brand">
        <strong>GI.ai</strong>
        <span>Takeoff</span>
      </div>
      <div className="tools">
        {TOOLS.map((t) => (
          <button
            key={t}
            type="button"
            className={props.tool === t ? "on" : ""}
            onClick={() => props.onTool(t)}
          >
            {toolLabel(t)}
          </button>
        ))}
      </div>
      {props.tool === "marker" ? (
        <select
          value={props.markerKind}
          onChange={(e) => props.onMarkerKind(e.target.value as MarkerKind)}
        >
          {MARKERS.map((k) => (
            <option key={k} value={k}>
              {MARKER_LABELS[k]}
            </option>
          ))}
        </select>
      ) : null}
      <label className="file">
        Open PDF
        <input
          type="file"
          accept="application/pdf"
          onChange={(e) => props.onPdf(e.target.files?.[0] ?? null)}
        />
      </label>
      <button type="button" onClick={() => props.onPdf(null)}>
        Demo grid
      </button>
      {props.pageCount > 1 ? (
        <span className="pager">
          <button
            type="button"
            disabled={props.pageNo <= 1}
            onClick={() => props.onPageNo(props.pageNo - 1)}
          >
            ←
          </button>
          {props.pageNo} / {props.pageCount}
          <button
            type="button"
            disabled={props.pageNo >= props.pageCount}
            onClick={() => props.onPageNo(props.pageNo + 1)}
          >
            →
          </button>
        </span>
      ) : null}
      <span className="spacer" />
      <button type="button" disabled={!props.canUndo} onClick={props.onUndo}>
        Undo
      </button>
      <button type="button" disabled={!props.canRedo} onClick={props.onRedo}>
        Redo
      </button>
    </div>
  );
}

function toolLabel(t: Tool): string {
  switch (t) {
    case "calibrate":
      return "Calibrate";
    case "trace":
      return "Trace";
    case "marker":
      return "Count";
    case "pan":
      return "Pan";
    default:
      return assertNever(t);
  }
}
