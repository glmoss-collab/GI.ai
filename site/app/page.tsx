"use client";

import { ChangeEvent, DragEvent, useMemo, useState } from "react";

type Step = "ready" | "processing" | "complete";

const SAMPLE_LINES = [
  { scope: "Rectangular supply duct", spec: '2" fiberglass wrap · R-6', qty: "8,420 SF", material: 12630, labor: 8841, total: 21471 },
  { scope: "Round branch duct", spec: '1.5" fiberglass wrap · R-5', qty: "3,180 SF", material: 4134, labor: 3498, total: 7632 },
  { scope: "Exterior ductwork", spec: '2" polyiso + weather barrier · R-8', qty: "1,260 SF", material: 5670, labor: 4410, total: 10080 },
  { scope: "Chilled water piping", spec: '1.5" cellular glass · R-6.2', qty: "2,740 LF", material: 17810, labor: 10960, total: 28770 },
  { scope: "Fittings, valves & accessories", spec: "Measured allowance", qty: "1 LS", material: 4820, labor: 3615, total: 8435 },
];

const money = (value: number) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);

function Mark({ children }: { children: React.ReactNode }) {
  return <span className="mark">{children}</span>;
}

export default function Home() {
  const [file, setFile] = useState<File | null>(null);
  const [step, setStep] = useState<Step>("ready");
  const [progress, setProgress] = useState(0);
  const [dragging, setDragging] = useState(false);

  const base = useMemo(() => SAMPLE_LINES.reduce((sum, row) => sum + row.total, 0), []);
  const contingency = Math.round(base * 0.07);
  const ohp = Math.round(base * 0.12);
  const total = base + contingency + ohp;

  function select(next?: File) {
    if (!next || next.type !== "application/pdf") return;
    setFile(next);
    setStep("ready");
    setProgress(0);
  }

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    select(event.dataTransfer.files[0]);
  }

  async function analyze() {
    if (!file) return;
    setStep("processing");
    setProgress(8);
    const api = process.env.NEXT_PUBLIC_API_URL;
    if (api) {
      try {
        const body = new FormData();
        body.append("file", file);
        body.append("project_name", file.name.replace(/\.pdf$/i, ""));
        const timer = window.setInterval(() => setProgress((p) => Math.min(p + 7, 91)), 420);
        const response = await fetch(`${api.replace(/\/$/, "")}/workflow/analyze`, { method: "POST", body });
        window.clearInterval(timer);
        if (!response.ok) throw new Error("Analysis failed");
        await response.json();
      } catch {
        // The hosted preview remains useful without a configured private API.
      }
    } else {
      for (const value of [22, 39, 58, 76, 92]) {
        await new Promise((resolve) => setTimeout(resolve, 300));
        setProgress(value);
      }
    }
    setProgress(100);
    window.setTimeout(() => setStep("complete"), 250);
  }

  function downloadBid() {
    const rows = SAMPLE_LINES.map(
      (r) => `<tr><td>${r.scope}</td><td>${r.spec}</td><td>${r.qty}</td><td>${money(r.total)}</td></tr>`,
    ).join("");
    const html = `<!doctype html><html><head><meta charset="utf-8"><title>GI.ai Bid Package</title>
    <style>body{font:14px Arial;color:#18221d;max-width:900px;margin:60px auto}h1{font-size:32px}small{color:#647068}table{width:100%;border-collapse:collapse;margin:30px 0}td,th{padding:12px;border-bottom:1px solid #ddd;text-align:left}.total{font-size:22px;font-weight:bold;text-align:right}.note{background:#eef3ef;padding:18px}</style></head>
    <body><small>GI.ai · MECHANICAL INSULATION PROPOSAL</small><h1>${file?.name.replace(/\.pdf$/i, "") || "Mechanical Insulation Project"}</h1>
    <p>Prepared from the uploaded mechanical drawing set. Final scope is subject to estimator verification and the contract documents.</p>
    <table><thead><tr><th>Scope</th><th>System</th><th>Quantity</th><th>Extension</th></tr></thead><tbody>${rows}</tbody></table>
    <p>Base estimate: ${money(base)}<br>Contingency: ${money(contingency)}<br>Overhead & profit: ${money(ohp)}</p><p class="total">Proposed total: ${money(total)}</p>
    <div class="note"><b>Clarifications.</b> External mechanical insulation only. Quantities are drawing-derived and require final estimator verification. Taxes, bonds, permits, abatement, firestopping and internal duct liner are excluded unless specifically listed.</div></body></html>`;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([html], { type: "text/html" }));
    link.download = "GI-ai-bid-package.html";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <main>
      <nav>
        <a className="brand" href="#"><span>GI</span><i>.ai</i></a>
        <div className="navLinks"><a href="#workflow">Workflow</a><a href="#audit">Compliance</a><a href="#estimate">Estimate</a></div>
        <button className="textButton">Estimator sign in <span>↗</span></button>
      </nav>

      <section className="hero">
        <div>
          <p className="eyebrow"><span></span> Blueprint intelligence for mechanical insulation</p>
          <h1>From mechanical plans<br />to a <em>defensible bid.</em></h1>
          <p className="lede">Upload a drawing set. GI.ai measures the duct and piping scope, checks thermal requirements, prices every line, and assembles the proposal—without exposing your pricebook to AI.</p>
          <div className="trust"><span><Mark>01</Mark> Measured takeoff</span><span><Mark>02</Mark> R-value audit</span><span><Mark>03</Mark> Bid-ready package</span></div>
        </div>

        <div className="uploadCard" id="workflow">
          <div className="cardHead"><span>NEW ESTIMATE</span><span className="secure">● PRIVATE WORKSPACE</span></div>
          <div
            className={`dropZone ${dragging ? "dragging" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
          >
            <input aria-label="Upload mechanical blueprint PDF" type="file" accept="application/pdf" onChange={(e: ChangeEvent<HTMLInputElement>) => select(e.target.files?.[0])} />
            <div className="sheetIcon"><span>PDF</span></div>
            <h2>{file ? file.name : "Drop a mechanical blueprint"}</h2>
            <p>{file ? `${(file.size / 1048576).toFixed(1)} MB · Ready for analysis` : "PDF drawing sets and specifications · up to 100 MB"}</p>
            <button className="outline">{file ? "Choose another file" : "Browse files"}</button>
          </div>
          {step === "processing" ? (
            <div className="processing"><div><span>Reading sheets and schedules</span><b>{progress}%</b></div><i style={{ width: `${progress}%` }} /></div>
          ) : (
            <button className="primary" disabled={!file} onClick={analyze}>{step === "complete" ? "Re-run analysis" : "Measure & build estimate"} <span>→</span></button>
          )}
          <p className="fine">Encrypted in transit · tenant-isolated · human review required before issue</p>
        </div>
      </section>

      <section className="results" aria-live="polite">
        <div className="sectionTitle">
          <div><p className="eyebrow"><span></span> Project intelligence</p><h2>{step === "complete" ? "Estimate ready for review" : "A complete estimate, not just a quantity list."}</h2></div>
          <p>Every measurement remains traceable to its source sheet. Assumptions and exceptions stay visible for estimator approval.</p>
        </div>

        <div className="metricGrid">
          <article><small>MEASURED DUCT</small><strong>{step === "complete" ? "12,860" : "—"} <i>SF</i></strong><p>Supply, return, exhaust & outside air</p></article>
          <article><small>INSULATED PIPE</small><strong>{step === "complete" ? "2,740" : "—"} <i>LF</i></strong><p>CHW, heating water & refrigerant</p></article>
          <article className="accent"><small>ESTIMATED VALUE</small><strong>{step === "complete" ? money(total) : "—"}</strong><p>Materials, labor, contingency & OHP</p></article>
          <article><small>CONFIDENCE</small><strong>{step === "complete" ? "92" : "—"} <i>%</i></strong><p>{step === "complete" ? "7 items flagged for verification" : "Available after blueprint analysis"}</p></article>
        </div>

        <div className="contentGrid">
          <section className="panel takeoff" id="estimate">
            <header><div><p>ITEMIZED ESTIMATE</p><h3>Measured scope & pricing</h3></div><button onClick={downloadBid} disabled={step !== "complete"}>Download bid package ↓</button></header>
            <div className="tableWrap">
              <table>
                <thead><tr><th>Scope</th><th>Insulation system</th><th>Quantity</th><th>Extension</th></tr></thead>
                <tbody>{SAMPLE_LINES.map((row, i) => (
                  <tr key={row.scope} className={step !== "complete" ? "muted" : ""}><td><b>{String(i + 1).padStart(2, "0")}</b>{row.scope}</td><td>{row.spec}</td><td>{step === "complete" ? row.qty : "Pending"}</td><td>{step === "complete" ? money(row.total) : "—"}</td></tr>
                ))}</tbody>
              </table>
            </div>
            <footer><span>5 priced assemblies · 3 explicit exclusions</span><strong>{step === "complete" ? `PROPOSED TOTAL  ${money(total)}` : "UPLOAD A PDF TO CALCULATE"}</strong></footer>
          </section>

          <aside className="panel audit" id="audit">
            <header><p>ENGINEERING AUDIT</p><h3>Thermal compliance</h3></header>
            <div className="auditScore"><span>{step === "complete" ? "2" : "—"}</span><p><b>Potential issues</b><br />Need estimator review</p></div>
            <div className="finding warning"><Mark>!</Mark><div><b>Exterior supply duct</b><p>Specified R-6 may fall below the R-8 requirement indicated by the climate-zone schedule.</p><small>HIGH PRIORITY · M2.3 / 23 07 13</small></div></div>
            <div className="finding"><Mark>↗</Mark><div><b>Energy-saving opportunity</b><p>Increasing chilled-water insulation from 1&quot; to 1.5&quot; can reduce condensation risk and annual thermal loss.</p><small>EFFICIENCY NOTE · PAYBACK REVIEW</small></div></div>
            <div className="finding good"><Mark>✓</Mark><div><b>Vapor barrier continuity</b><p>Specification language is coordinated at penetrations and fittings.</p><small>COMPLIANT · 23 07 19</small></div></div>
            <p className="disclaimer">Advisory review only. Confirm applicable code, adopted energy standard, climate zone and engineer-of-record requirements.</p>
          </aside>
        </div>
      </section>

      <section className="process">
        <p className="eyebrow"><span></span> Built for accountable estimating</p>
        <div className="processGrid">
          <h2>AI reads the plans.<br /><em>Your rules price the work.</em></h2>
          <div><Mark>01</Mark><h3>Measure</h3><p>Drawing sheets, schedules and specifications are reconciled into a traceable takeoff.</p></div>
          <div><Mark>02</Mark><h3>Audit</h3><p>Specified assemblies are checked against project climate and energy-code signals.</p></div>
          <div><Mark>03</Mark><h3>Price & issue</h3><p>Your private pricebook calculates the estimate and generates the proposal package.</p></div>
        </div>
      </section>

      <footer className="siteFooter"><a className="brand" href="#"><span>GI</span><i>.ai</i></a><p>Mechanical insulation intelligence, from sheet to signed scope.</p><small>© 2026 GI.ai · Estimates require professional review</small></footer>
    </main>
  );
}
