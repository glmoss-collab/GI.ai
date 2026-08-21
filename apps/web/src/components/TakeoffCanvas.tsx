import { useEffect, useRef, useState, type PointerEvent, type WheelEvent } from "react";
import * as pdfjs from "pdfjs-dist";
import pdfWorker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {
  polylineLengthPdf,
  runLengthFeet,
  sizeLabel,
  sqft,
  parseTag,
} from "../lib/takeoff-calculator";
import { DEMO_HEIGHT, DEMO_PX_PER_FOOT, DEMO_WIDTH, feetPerPdfUnitFromCalibration } from "../lib/scale";
import type {
  MarkerItem,
  MarkerKind,
  MaterialPath,
  PageScale,
  Point,
  Tool,
  TraceItem,
} from "../lib/types";
import { MARKER_LABELS, assertNever } from "../lib/types";

pdfjs.GlobalWorkerOptions.workerSrc = pdfWorker;

interface ViewportLike {
  width: number;
  height: number;
  convertToPdfPoint: (x: number, y: number) => number[];
  convertToViewportPoint: (x: number, y: number) => number[];
}

interface Props {
  pdfFile: File | null;
  pageNo: number;
  onPageCount?: (n: number) => void;
  tool: Tool;
  activeTag: string;
  materialPath: MaterialPath;
  markerKind: MarkerKind;
  scale: PageScale | null;
  onCalibrated: (scale: PageScale, warning?: string) => void;
  items: TraceItem[];
  markers: MarkerItem[];
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onAddTrace: (item: TraceItem) => void;
  onAddMarker: (item: MarkerItem) => void;
  allowanceIn: number;
}

export function TakeoffCanvas(props: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const viewportRef = useRef<ViewportLike | null>(null);
  const [pageSize, setPageSize] = useState({ w: DEMO_WIDTH, h: DEMO_HEIGHT });
  const [zoom, setZoom] = useState(0.45);
  const [draft, setDraft] = useState<Point[]>([]);
  const [cursor, setCursor] = useState<Point | null>(null);
  const [calib, setCalib] = useState<Point[]>([]);
  const [calibFeet, setCalibFeet] = useState("10");
  const [pdfError, setPdfError] = useState<string | null>(null);
  const [panning, setPanning] = useState(false);
  const panOrigin = useRef<{ x: number; y: number; sl: number; st: number } | null>(null);
  const shellRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    async function render() {
      setPdfError(null);
      const canvas = canvasRef.current;
      if (!canvas) return;
      if (!props.pdfFile) {
        viewportRef.current = identityViewport(DEMO_WIDTH, DEMO_HEIGHT);
        setPageSize({ w: DEMO_WIDTH, h: DEMO_HEIGHT });
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        canvas.width = DEMO_WIDTH;
        canvas.height = DEMO_HEIGHT;
        drawDemoGrid(ctx);
        return;
      }
      try {
        const buf = await props.pdfFile.arrayBuffer();
        const doc = await pdfjs.getDocument({ data: buf }).promise;
        props.onPageCount?.(doc.numPages);
        const page = await doc.getPage(props.pageNo);
        const viewport = page.getViewport({ scale: 1.5 });
        if (cancelled) return;
        viewportRef.current = viewport;
        setPageSize({ w: viewport.width, h: viewport.height });
        canvas.width = viewport.width;
        canvas.height = viewport.height;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        await page.render({ canvasContext: ctx, viewport }).promise;
      } catch (err) {
        setPdfError(err instanceof Error ? err.message : "PDF render failed");
      }
    }
    void render();
    return () => {
      cancelled = true;
    };
  }, [props.pdfFile, props.pageNo]);

  const toPdf = (clientX: number, clientY: number): Point | null => {
    const svg = svgRef.current;
    const vp = viewportRef.current;
    if (!svg || !vp) return null;
    const rect = svg.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return null;
    const vx = ((clientX - rect.left) / rect.width) * vp.width;
    const vy = ((clientY - rect.top) / rect.height) * vp.height;
    const [x, y] = vp.convertToPdfPoint(vx, vy);
    return { x, y };
  };

  const toView = (p: Point): Point => {
    const vp = viewportRef.current;
    if (!vp) return p;
    const [x, y] = vp.convertToViewportPoint(p.x, p.y);
    return { x, y };
  };

  const handlePointerDown = (e: PointerEvent<SVGSVGElement>) => {
    if (e.button === 1 || props.tool === "pan" || e.shiftKey) {
      const shell = shellRef.current;
      if (!shell) return;
      setPanning(true);
      panOrigin.current = {
        x: e.clientX,
        y: e.clientY,
        sl: shell.scrollLeft,
        st: shell.scrollTop,
      };
      (e.target as Element).setPointerCapture(e.pointerId);
      return;
    }
    const p = toPdf(e.clientX, e.clientY);
    if (!p) return;

    switch (props.tool) {
      case "calibrate":
        setCalib((pts) => (pts.length >= 2 ? [p] : [...pts, p]));
        break;
      case "trace": {
        if (e.detail === 2) {
          finishDraft();
          return;
        }
        setDraft((d) => [...d, p]);
        break;
      }
      case "marker":
        props.onAddMarker({
          id: crypto.randomUUID(),
          kind: props.markerKind,
          point: p,
          pageNo: props.pageNo,
          quantity: 1,
        });
        break;
      default:
        assertNever(props.tool);
    }
  };

  const handlePointerMove = (e: PointerEvent<SVGSVGElement>) => {
    if (panning && panOrigin.current && shellRef.current) {
      const dx = e.clientX - panOrigin.current.x;
      const dy = e.clientY - panOrigin.current.y;
      shellRef.current.scrollLeft = panOrigin.current.sl - dx;
      shellRef.current.scrollTop = panOrigin.current.st - dy;
      return;
    }
    setCursor(toPdf(e.clientX, e.clientY));
  };

  const handlePointerUp = () => setPanning(false);

  const finishDraft = () => {
    if (draft.length < 2) {
      setDraft([]);
      return;
    }
    try {
      const size = parseTag(props.activeTag);
      props.onAddTrace({
        id: crypto.randomUUID(),
        points: draft,
        size,
        materialPath: props.materialPath,
        pageNo: props.pageNo,
      });
    } catch {
      /* palette tags are pre-validated */
    }
    setDraft([]);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key === "Enter") {
        e.preventDefault();
        finishDraft();
      } else if (e.key === "Escape") {
        setDraft([]);
        setCalib([]);
      } else if (e.key === "Backspace" && draft.length > 0) {
        e.preventDefault();
        setDraft((d) => d.slice(0, -1));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const commitCalibration = () => {
    if (calib.length < 2) return;
    const known = Number(calibFeet);
    if (!Number.isFinite(known) || known <= 0) return;
    const feetPer = feetPerPdfUnitFromCalibration(calib[0], calib[1], known);
    let warning: string | undefined;
    if (props.scale) {
      const ratio = Math.abs(feetPer - props.scale.feetPerPdfUnit) / props.scale.feetPerPdfUnit;
      if (ratio > 0.02) {
        warning = `New scale disagrees with the last calibration by ${(ratio * 100).toFixed(1)}%. Recheck the graphic scale bar before tracing.`;
      }
    }
    props.onCalibrated(
      { feetPerPdfUnit: feetPer, points: [calib[0], calib[1]], knownFeet: known },
      warning,
    );
    setCalib([]);
  };

  const livePoints = cursor && draft.length > 0 ? [...draft, cursor] : draft;
  const liveLf =
    props.scale && livePoints.length >= 2
      ? polylineLengthPdf(livePoints) * props.scale.feetPerPdfUnit
      : 0;

  let liveSqft = 0;
  try {
    if (liveLf > 0) liveSqft = sqft(parseTag(props.activeTag), liveLf, props.allowanceIn);
  } catch {
    liveSqft = 0;
  }

  const onWheel = (e: WheelEvent) => {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    const next = Math.min(2.5, Math.max(0.2, zoom * (e.deltaY > 0 ? 0.9 : 1.1)));
    setZoom(next);
  };

  return (
    <div className="canvas-wrap">
      <div className="canvas-toolbar">
        <span className="hint">
          {toolHint(props.tool, draft.length, calib.length, Boolean(props.scale))}
        </span>
        <span className="spacer" />
        <button type="button" onClick={() => setZoom((z) => Math.max(0.2, z / 1.15))}>
          −
        </button>
        <span className="zoom-label">{Math.round(zoom * 100)}%</span>
        <button type="button" onClick={() => setZoom((z) => Math.min(2.5, z * 1.15))}>
          +
        </button>
        {draft.length >= 2 ? (
          <button type="button" className="primary" onClick={finishDraft}>
            Close run
          </button>
        ) : null}
        {draft.length > 0 ? (
          <button
            type="button"
            onClick={() => setDraft((d) => d.slice(0, -1))}
          >
            Drop last point
          </button>
        ) : null}
      </div>
      {pdfError ? <div className="banner warn">{pdfError}</div> : null}
      <div className="canvas-shell" ref={shellRef} onWheel={onWheel}>
        <div
          className="canvas-stage"
          style={{
            width: pageSize.w * zoom,
            height: pageSize.h * zoom,
          }}
        >
          <div
            className="canvas-inner"
            style={{
              width: pageSize.w,
              height: pageSize.h,
              transform: `scale(${zoom})`,
            }}
          >
            <canvas ref={canvasRef} className="pdf-layer" />
            <svg
              ref={svgRef}
              className="overlay"
              width={pageSize.w}
              height={pageSize.h}
              viewBox={`0 0 ${pageSize.w} ${pageSize.h}`}
              onPointerDown={handlePointerDown}
              onPointerMove={handlePointerMove}
              onPointerUp={handlePointerUp}
              onPointerLeave={() => setCursor(null)}
              onDoubleClick={(e) => {
                e.preventDefault();
                if (props.tool === "trace") finishDraft();
              }}
            >
              {props.items
                .filter((it) => it.pageNo === props.pageNo)
                .map((it) => (
                  <TraceShape
                    key={it.id}
                    item={it}
                    toView={toView}
                    selected={it.id === props.selectedId}
                    scale={props.scale}
                    allowanceIn={props.allowanceIn}
                    onSelect={() => props.onSelect(it.id)}
                  />
                ))}
              {props.markers
                .filter((m) => m.pageNo === props.pageNo)
                .map((m) => {
                  const v = toView(m.point);
                  const selected = m.id === props.selectedId;
                  return (
                    <g
                      key={m.id}
                      className={selected ? "marker selected" : "marker"}
                      onClick={(e) => {
                        e.stopPropagation();
                        props.onSelect(m.id);
                      }}
                    >
                      <circle cx={v.x} cy={v.y} r={8} />
                      <text x={v.x + 10} y={v.y - 8}>
                        {MARKER_LABELS[m.kind]}
                      </text>
                    </g>
                  );
                })}
              {livePoints.length > 0 ? (
                <polyline
                  className="draft"
                  fill="none"
                  points={livePoints.map((p) => {
                    const v = toView(p);
                    return `${v.x},${v.y}`;
                  }).join(" ")}
                />
              ) : null}
              {livePoints.map((p, i) => {
                const v = toView(p);
                return <circle key={i} className="draft-pt" cx={v.x} cy={v.y} r={3.5} />;
              })}
              {calib.map((p, i) => {
                const v = toView(p);
                return <circle key={`c${i}`} className="calib-pt" cx={v.x} cy={v.y} r={5} />;
              })}
              {calib.length === 2 ? (
                <line
                  className="calib-line"
                  x1={toView(calib[0]).x}
                  y1={toView(calib[0]).y}
                  x2={toView(calib[1]).x}
                  y2={toView(calib[1]).y}
                />
              ) : null}
              {liveLf > 0 && livePoints.length >= 2 ? (
                <text
                  className="live-label"
                  x={toView(livePoints[livePoints.length - 1]).x + 8}
                  y={toView(livePoints[livePoints.length - 1]).y - 8}
                >
                  {liveLf.toFixed(1)} LF · {liveSqft.toFixed(0)} SQFT
                </text>
              ) : null}
            </svg>
          </div>
        </div>
      </div>
      {calib.length === 2 ? (
        <form
          className="calib-form"
          onSubmit={(e) => {
            e.preventDefault();
            commitCalibration();
          }}
        >
          <label>
            This distance is
            <input
              type="number"
              min={0.01}
              step="any"
              value={calibFeet}
              onChange={(e) => setCalibFeet(e.target.value)}
              autoFocus
            />
            feet
          </label>
          <button type="submit" className="primary">
            Set scale
          </button>
          <button type="button" onClick={() => setCalib([])}>
            Cancel
          </button>
        </form>
      ) : null}
    </div>
  );
}

function TraceShape(props: {
  item: TraceItem;
  toView: (p: Point) => Point;
  selected: boolean;
  scale: PageScale | null;
  allowanceIn: number;
  onSelect: () => void;
}) {
  const pts = props.item.points.map(props.toView);
  if (pts.length < 2) return null;
  const mid = pts[Math.floor(pts.length / 2)];
  const lf = runLengthFeet(props.item, props.scale?.feetPerPdfUnit ?? null);
  const area = sqft(props.item.size, lf, props.allowanceIn);
  const color = props.item.materialPath === "board" ? "#d97706" : "#38bdf8";
  return (
    <g className={props.selected ? "run selected" : "run"} onClick={props.onSelect}>
      <polyline
        points={pts.map((p) => `${p.x},${p.y}`).join(" ")}
        fill="none"
        stroke={color}
        strokeWidth={props.selected ? 5 : 3}
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      <polyline
        points={pts.map((p) => `${p.x},${p.y}`).join(" ")}
        fill="none"
        stroke="transparent"
        strokeWidth={14}
      />
      <text x={mid.x + 6} y={mid.y - 6} fill={color}>
        {sizeLabel(props.item.size)} · {lf.toFixed(1)} LF · {area.toFixed(0)} SF
      </text>
    </g>
  );
}

function identityViewport(w: number, h: number): ViewportLike {
  return {
    width: w,
    height: h,
    convertToPdfPoint: (x, y) => [x, y],
    convertToViewportPoint: (x, y) => [x, y],
  };
}

function drawDemoGrid(ctx: CanvasRenderingContext2D) {
  ctx.fillStyle = "#f4f1ea";
  ctx.fillRect(0, 0, DEMO_WIDTH, DEMO_HEIGHT);
  ctx.strokeStyle = "#d7d0c4";
  ctx.lineWidth = 1;
  for (let x = 0; x <= DEMO_WIDTH; x += DEMO_PX_PER_FOOT) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, DEMO_HEIGHT);
    ctx.stroke();
  }
  for (let y = 0; y <= DEMO_HEIGHT; y += DEMO_PX_PER_FOOT) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(DEMO_WIDTH, y);
    ctx.stroke();
  }
  ctx.strokeStyle = "#b7ad9c";
  for (let x = 0; x <= DEMO_WIDTH; x += DEMO_PX_PER_FOOT * 5) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, DEMO_HEIGHT);
    ctx.stroke();
  }
  ctx.fillStyle = "#6b6258";
  ctx.font = "22px ui-sans-serif, system-ui, sans-serif";
  ctx.fillText("Demo sheet — each square is 1 foot after default calibration (48 px/ft).", 32, 40);
  ctx.fillText("Upload a PDF to take off a real plan. Calibrate against the graphic scale bar.", 32, 72);
}

function toolHint(tool: Tool, draftLen: number, calibLen: number, hasScale: boolean): string {
  switch (tool) {
    case "pan":
      return "Pan: drag, or hold Shift. Ctrl/⌘ + wheel zooms.";
    case "calibrate":
      if (calibLen === 0) return "Calibrate: click point A on a known dimension.";
      if (calibLen === 1) return "Calibrate: click point B.";
      return "Enter the real-world length of A→B.";
    case "trace":
      if (!hasScale) return "Calibrate the page before tracing — unscaled runs have 0 LF.";
      if (draftLen === 0) return "Trace: click along the run. Double-click or Enter to close.";
      return "Click next vertex. Double-click / Enter closes. Esc cancels. Backspace drops a point.";
    case "marker":
      return "Click to place the selected accessory.";
    default:
      return assertNever(tool);
  }
}
