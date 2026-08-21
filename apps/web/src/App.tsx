import { useCallback, useEffect, useMemo, useState } from "react";
import { JobConfigPanel } from "./components/JobConfig";
import { SizePalette } from "./components/SizePalette";
import { TakeoffCanvas } from "./components/TakeoffCanvas";
import { TakeoffSummary } from "./components/TakeoffSummary";
import { Toolbar } from "./components/Toolbar";
import { exportTakeoffXlsx } from "./lib/excel-export";
import { useHistory } from "./lib/history";
import { DEFAULT_PALETTE } from "./lib/palette";
import { EMPTY_JOB, loadPersisted, savePersisted } from "./lib/persist";
import { DEMO_PX_PER_FOOT } from "./lib/scale";
import { DEFAULT_ALLOWANCE_IN, parseTag } from "./lib/takeoff-calculator";
import type {
  JobConfig,
  MarkerItem,
  MarkerKind,
  MaterialPath,
  PageScale,
  Tool,
  TraceItem,
} from "./lib/types";

interface Drawing {
  items: TraceItem[];
  markers: MarkerItem[];
}

const DEMO_SCALE: PageScale = {
  feetPerPdfUnit: 1 / DEMO_PX_PER_FOOT,
  points: [
    { x: 0, y: 0 },
    { x: DEMO_PX_PER_FOOT, y: 0 },
  ],
  knownFeet: 1,
};

export function App() {
  const persisted = useMemo(() => loadPersisted(), []);
  const [job, setJob] = useState<JobConfig>(persisted?.job ?? EMPTY_JOB);
  const [activeTag, setActiveTag] = useState(persisted?.activeTag ?? "10x10");
  const [customTag, setCustomTag] = useState("");
  const [materialPath, setMaterialPath] = useState<MaterialPath>("blanket");
  const [tool, setTool] = useState<Tool>("trace");
  const [markerKind, setMarkerKind] = useState<MarkerKind>("diffuser");
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [pageNo, setPageNo] = useState(1);
  const [pageCount, setPageCount] = useState(1);
  const [scale, setScale] = useState<PageScale | null>(persisted?.scale ?? DEMO_SCALE);
  const [scaleWarning, setScaleWarning] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [apiStatus, setApiStatus] = useState<"unknown" | "up" | "down">("unknown");
  const [projectId, setProjectId] = useState<string | null>(persisted?.projectId ?? null);
  const [exporting, setExporting] = useState(false);
  const drawing = useHistory<Drawing>({
    items: persisted?.items ?? [],
    markers: persisted?.markers ?? [],
  });

  useEffect(() => {
    savePersisted({
      job,
      items: drawing.value.items,
      markers: drawing.value.markers,
      scale,
      activeTag,
      projectId,
    });
  }, [job, drawing.value, scale, activeTag, projectId]);

  useEffect(() => {
    let cancelled = false;
    fetch("/api/health")
      .then((r) => {
        if (!cancelled) setApiStatus(r.ok ? "up" : "down");
      })
      .catch(() => {
        if (!cancelled) setApiStatus("down");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (apiStatus !== "up") return;
    const payload = drawing.value.items.map((it) => ({
      id: it.id,
      page_no: it.pageNo,
      tag: it.size.rawTag || undefined,
      shape: it.size.shape,
      width_in: it.size.widthIn,
      height_in: it.size.heightIn,
      diameter_in: it.size.diameterIn,
      system_type: it.size.systemType,
      material_path: it.materialPath,
      linear_feet: it.lengthOverrideFt ?? 0,
      points: it.points.map((p) => [p.x, p.y]),
    }));
    const counts: Record<string, number> = {};
    for (const m of drawing.value.markers) {
      counts[m.kind] = (counts[m.kind] ?? 0) + m.quantity;
    }

    async function sync() {
      let pid = projectId;
      if (!pid) {
        const created = await fetch("/api/projects", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: job.name || "Untitled takeoff", job }),
        });
        if (!created.ok) return;
        const body = (await created.json()) as { id: string };
        pid = body.id;
        setProjectId(pid);
      }
      await fetch(`/api/projects/${pid}/items`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(
          payload.map((it, i) => {
            const src = drawing.value.items[i];
            const lf =
              src.lengthOverrideFt ??
              (scale ? polylineFeet(src) * scale.feetPerPdfUnit : 0);
            return { ...it, linear_feet: lf };
          }),
        ),
      });
      await fetch(`/api/projects/${pid}/accessories`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ counts }),
      });
    }
    const t = window.setTimeout(() => void sync(), 600);
    return () => window.clearTimeout(t);
  }, [apiStatus, drawing.value, job, projectId, scale]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) drawing.redo();
        else drawing.undo();
        return;
      }
      if (e.key >= "1" && e.key <= "9") {
        const entry = DEFAULT_PALETTE.find((p) => p.shortcut === e.key);
        if (entry) setActiveTag(entry.tag);
      }
      if (e.key === "c") setTool("calibrate");
      if (e.key === "t") setTool("trace");
      if (e.key === "m") setTool("marker");
      if (e.key === "h") setTool("pan");
      if (e.key === "Delete" || e.key === "Backspace") {
        if (selectedId) {
          e.preventDefault();
          drawing.set((d) => ({
            items: d.items.filter((i) => i.id !== selectedId),
            markers: d.markers.filter((i) => i.id !== selectedId),
          }));
          setSelectedId(null);
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawing, selectedId]);

  const onPdf = useCallback((file: File | null) => {
    setPdfFile(file);
    setPageNo(1);
    setPageCount(1);
    setScale(file ? null : DEMO_SCALE);
    setScaleWarning(file ? "Calibrate this page against the graphic scale bar before tracing." : null);
    setTool(file ? "calibrate" : "trace");
  }, []);

  const exportXlsx = async () => {
    setExporting(true);
    try {
      if (apiStatus === "up" && projectId) {
        const resp = await fetch(`/api/projects/${projectId}/export.xlsx`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            adhesive: job.adhesive,
            travel_hours_from_athens: job.travelHours,
            allowance_in: DEFAULT_ALLOWANCE_IN,
          }),
        });
        if (resp.ok) {
          const blob = await resp.blob();
          downloadBlob(blob, `${job.name || "takeoff"}.xlsx`);
          return;
        }
      }
      const blob = await exportTakeoffXlsx({
        job,
        items: drawing.value.items,
        markers: drawing.value.markers,
        feetPerPdfUnit: scale?.feetPerPdfUnit ?? null,
        allowanceIn: DEFAULT_ALLOWANCE_IN,
      });
      downloadBlob(blob, `${job.name || "takeoff"}.xlsx`);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="app">
      <Toolbar
        tool={tool}
        onTool={setTool}
        markerKind={markerKind}
        onMarkerKind={setMarkerKind}
        onPdf={onPdf}
        pageNo={pageNo}
        pageCount={pageCount}
        onPageNo={setPageNo}
        onUndo={drawing.undo}
        onRedo={drawing.redo}
        canUndo={drawing.canUndo}
        canRedo={drawing.canRedo}
      />
      {scaleWarning ? <div className="banner warn">{scaleWarning}</div> : null}
      <div className="workspace">
        <div className="left">
          <JobConfigPanel job={job} onChange={setJob} apiStatus={apiStatus} />
          <SizePalette
            activeTag={activeTag}
            onSelect={(tag) => {
              try {
                parseTag(tag);
                setActiveTag(tag);
                setTool("trace");
              } catch {
                /* ignore */
              }
            }}
            materialPath={materialPath}
            onMaterialPath={setMaterialPath}
            allowanceIn={DEFAULT_ALLOWANCE_IN}
            customTag={customTag}
            onCustomTag={setCustomTag}
          />
        </div>
        <TakeoffCanvas
          pdfFile={pdfFile}
          pageNo={pageNo}
          onPageCount={setPageCount}
          tool={tool}
          activeTag={activeTag}
          materialPath={materialPath}
          markerKind={markerKind}
          scale={scale}
          onCalibrated={(next, warning) => {
            setScale(next);
            setScaleWarning(warning ?? null);
            setTool("trace");
          }}
          items={drawing.value.items}
          markers={drawing.value.markers}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onAddTrace={(item) => drawing.set((d) => ({ ...d, items: [...d.items, item] }))}
          onAddMarker={(item) => drawing.set((d) => ({ ...d, markers: [...d.markers, item] }))}
          allowanceIn={DEFAULT_ALLOWANCE_IN}
        />
        <TakeoffSummary
          items={drawing.value.items}
          markers={drawing.value.markers}
          scale={scale}
          allowanceIn={DEFAULT_ALLOWANCE_IN}
          job={job}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onChangeLength={(id, feet) =>
            drawing.set((d) => ({
              ...d,
              items: d.items.map((it) =>
                it.id === id ? { ...it, lengthOverrideFt: feet } : it,
              ),
            }))
          }
          onDelete={(id) =>
            drawing.set((d) => ({
              items: d.items.filter((i) => i.id !== id),
              markers: d.markers.filter((i) => i.id !== id),
            }))
          }
          onExport={() => void exportXlsx()}
          exporting={exporting}
        />
      </div>
    </div>
  );
}

function polylineFeet(item: TraceItem): number {
  let d = 0;
  for (let i = 1; i < item.points.length; i++) {
    d += Math.hypot(
      item.points[i].x - item.points[i - 1].x,
      item.points[i].y - item.points[i - 1].y,
    );
  }
  return d;
}

function downloadBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
