import ExcelJS from "exceljs";
import {
  RECT_COLUMNS_CALC1,
  RECT_COLUMNS_CALC2,
  ROUND_COLUMNS_CALC1,
  ROUND_COLUMNS_CALC2,
  aggregate,
  blanketRolls,
  columnFor,
  parseTag,
  runLengthFeet,
  sqft,
  sqftPerLf,
} from "./takeoff-calculator";
import type { JobConfig, MarkerItem, TraceItem } from "./types";
import { MARKER_LABELS } from "./types";

export async function exportTakeoffXlsx(opts: {
  job: JobConfig;
  items: TraceItem[];
  markers: MarkerItem[];
  feetPerPdfUnit: number | null;
  allowanceIn: number;
}): Promise<Blob> {
  const wb = new ExcelJS.Workbook();
  wb.creator = "GI.ai Takeoff";
  const totals = aggregate(opts.items, opts.feetPerPdfUnit, opts.allowanceIn);
  const accessoryCounts = countMarkers(opts.markers);

  writeJobConfig(wb.addWorksheet("Job_Config"), opts.job, opts.allowanceIn);
  writeSizeSheet(wb.addWorksheet("CALC1"), {
    title: "CALC1 — Blanket (concealed wrap)",
    items: opts.items.filter((i) => i.materialPath === "blanket"),
    feetPerPdfUnit: opts.feetPerPdfUnit,
    allowanceIn: opts.allowanceIn,
    rectColumns: RECT_COLUMNS_CALC1,
    roundColumns: ROUND_COLUMNS_CALC1,
    rectSqft: totals.rectSqftBlanket,
    roundSqft: totals.roundSqftBlanket,
    accessories: accessoryCounts,
    board: false,
  });
  writeSizeSheet(wb.addWorksheet("calc2"), {
    title: "calc2 — Board (exposed)",
    items: opts.items.filter((i) => i.materialPath === "board"),
    feetPerPdfUnit: opts.feetPerPdfUnit,
    allowanceIn: opts.allowanceIn,
    rectColumns: RECT_COLUMNS_CALC2,
    roundColumns: ROUND_COLUMNS_CALC2,
    rectSqft: totals.rectSqftBoard,
    roundSqft: totals.roundSqftBoard,
    accessories: accessoryCounts,
    board: true,
  });
  writePriced(wb.addWorksheet("Priced_Summary"), opts.job, totals, accessoryCounts);

  const buf = await wb.xlsx.writeBuffer();
  return new Blob([buf], {
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });
}

function countMarkers(markers: MarkerItem[]): Record<string, number> {
  const out: Record<string, number> = {};
  for (const m of markers) {
    out[m.kind] = (out[m.kind] ?? 0) + m.quantity;
  }
  return out;
}

function writeJobConfig(ws: ExcelJS.Worksheet, job: JobConfig, allowanceIn: number) {
  ws.getCell("A1").value = "DUCT TAKE OFF CALCULATOR";
  ws.getCell("A1").font = { bold: true, size: 16 };
  ws.getCell("A3").value = "JOB INFORMATION";
  const fields: [string, string | number][] = [
    ["Job Name:", job.name],
    ["Job Location:", job.location],
    ["Contractor:", job.contractor],
    ["Estimator:", job.estimator],
    ["Date:", job.date],
    ["Adhesive:", job.adhesive],
    ["Travel hours from Athens:", job.travelHours],
    ["Wrap allowance (in):", allowanceIn],
  ];
  fields.forEach(([label, value], i) => {
    ws.getCell(4 + i, 1).value = label;
    ws.getCell(4 + i, 2).value = value;
  });
  ws.getCell("A14").value = "ROLL PRICING (from Job Config — not shipped rates)";
  ws.getCell("A17").value = "Adhesive Type";
  ws.getCell("B17").value = "Base Price/Roll";
  (["fsk_tape", "wire_banding", "mastic"] as const).forEach((key, i) => {
    ws.getCell(18 + i, 1).value = key;
    ws.getCell(18 + i, 2).value = job.adhesivePrices[key];
  });
  ws.getCell("A22").value = "Board $/SQFT";
  ws.getCell("B22").value = job.boardPerSqft;
  ws.getCell("A23").value = "Roll SQFT";
  ws.getCell("B23").value = job.rollSqft;
  ws.getColumn(1).width = 42;
  ws.getColumn(2).width = 22;
}

function writeSizeSheet(
  ws: ExcelJS.Worksheet,
  opts: {
    title: string;
    items: TraceItem[];
    feetPerPdfUnit: number | null;
    allowanceIn: number;
    rectColumns: readonly number[];
    roundColumns: readonly number[];
    rectSqft: number;
    roundSqft: number;
    accessories: Record<string, number>;
    board: boolean;
  },
) {
  ws.getCell("A1").value = opts.title;
  ws.getCell("A3").value = "SQFT/LF";
  ws.getCell("A4").value = 'Size"';
  ws.getCell("A5").value = "LF Total:";
  ws.getCell("A6").value = "SQFT:";

  const lfRect: Record<number, number> = {};
  const sqRect: Record<number, number> = {};
  for (const c of opts.rectColumns) {
    lfRect[c] = 0;
    sqRect[c] = 0;
  }
  const lfRound: Record<number, number> = {};
  const sqRound: Record<number, number> = {};
  for (const c of opts.roundColumns) {
    lfRound[c] = 0;
    sqRound[c] = 0;
  }

  for (const item of opts.items) {
    const lf = runLengthFeet(item, opts.feetPerPdfUnit);
    const area = sqft(item.size, lf, opts.allowanceIn);
    const col = columnFor(item.size, item.materialPath);
    if (item.size.shape === "RECT" && col in lfRect) {
      lfRect[col] += lf;
      sqRect[col] += area;
    } else if (item.size.shape === "ROUND" && col in lfRound) {
      lfRound[col] += lf;
      sqRound[col] += area;
    }
  }

  opts.rectColumns.forEach((size, i) => {
    const col = i + 2;
    const dummy = parseTag(`${size / 2}x${size / 2}`);
    ws.getCell(3, col).value = round4(sqftPerLf(dummy, opts.allowanceIn));
    ws.getCell(4, col).value = size;
    ws.getCell(5, col).value = round3(lfRect[size] ?? 0);
    ws.getCell(6, col).value = round3(sqRect[size] ?? 0);
    ws.getColumn(col).width = 8;
  });

  const roundStart = opts.rectColumns.length + 4;
  ws.getCell(2, roundStart).value = "ROUND";
  opts.roundColumns.forEach((size, i) => {
    const col = roundStart + 1 + i;
    const dummy = parseTag(`${size}" RD`);
    ws.getCell(3, col).value = round4(sqftPerLf(dummy, opts.allowanceIn));
    ws.getCell(4, col).value = size <= 8 ? '<8"' : size;
    ws.getCell(5, col).value = round3(lfRound[size] ?? 0);
    ws.getCell(6, col).value = round3(sqRound[size] ?? 0);
    ws.getColumn(col).width = 8;
  });

  ws.getCell("A8").value = "SUMMARY";
  ws.getCell("A9").value = "Rectangular Duct SQFT:";
  ws.getCell("B9").value = round3(opts.rectSqft);
  ws.getCell("A10").value = "Round Duct SQFT:";
  ws.getCell("B10").value = round3(opts.roundSqft);
  ws.getCell("A11").value = "TOTAL SQFT:";
  ws.getCell("B11").value = round3(opts.rectSqft + opts.roundSqft);
  ws.getCell("A13").value = "Accessories";
  if (!opts.board) {
    ws.getCell("A14").value = "Drains (unverified unit)";
    ws.getCell("B14").value = opts.accessories.drain ?? 0;
    ws.getCell("A15").value = "Diffusers";
    ws.getCell("B15").value = opts.accessories.diffuser ?? 0;
    ws.getCell("A16").value = "Grease wrap markers";
    ws.getCell("B16").value = opts.accessories.grease_wrap ?? 0;
    ws.getCell("A17").value = "Cassettes (unverified unit)";
    ws.getCell("B17").value = opts.accessories.cassette ?? 0;
  } else {
    ws.getCell("A14").value = "Units + condensate";
    ws.getCell("B14").value = opts.accessories.condensate_drain ?? 0;
    ws.getCell("A15").value = "Outdoor AJAC";
    ws.getCell("B15").value = opts.accessories.outdoor_unit_ajac ?? 0;
  }
  ws.getColumn(1).width = 36;
}

function writePriced(
  ws: ExcelJS.Worksheet,
  job: JobConfig,
  totals: ReturnType<typeof aggregate>,
  accessories: Record<string, number>,
) {
  const { rolls, wasteSqft } = blanketRolls(totals.totalSqftBlanket, job.rollSqft);
  const pricePerRoll =
    job.adhesivePrices[job.adhesive] + job.travelPerRollHour * job.travelHours;
  const blanketCost = rolls * pricePerRoll;
  const boardCost = totals.totalSqftBoard * job.boardPerSqft;

  ws.getCell("A1").value = "PRICED SUMMARY";
  ws.getCell("A1").font = { bold: true, size: 16 };
  const rows: [string, number][] = [
    ["Blanket SQFT", round3(totals.totalSqftBlanket)],
    ["Blanket rolls", rolls],
    ["Price / roll", pricePerRoll],
    ["Blanket cost", round2(blanketCost)],
    ["Waste SQFT", round3(wasteSqft)],
    ["Board SQFT", round3(totals.totalSqftBoard)],
    ["Board $/SQFT", job.boardPerSqft],
    ["Board cost", round2(boardCost)],
  ];
  rows.forEach(([label, value], i) => {
    ws.getCell(5 + i, 1).value = label;
    ws.getCell(5 + i, 2).value = value;
  });
  ws.getCell("A15").value = "Accessories (counts only — enter rates on Job Config)";
  let r = 16;
  for (const [kind, qty] of Object.entries(accessories)) {
    const label = kind in MARKER_LABELS ? MARKER_LABELS[kind as keyof typeof MARKER_LABELS] : kind;
    ws.getCell(r, 1).value = label;
    ws.getCell(r, 2).value = qty;
    r += 1;
  }
  ws.getCell(r + 1, 1).value = "JOB TOTAL (materials, rates from Job Config)";
  ws.getCell(r + 1, 2).value = round2(blanketCost + boardCost);
  ws.getColumn(1).width = 48;
}

function round2(n: number) {
  return Math.round(n * 100) / 100;
}
function round3(n: number) {
  return Math.round(n * 1000) / 1000;
}
function round4(n: number) {
  return Math.round(n * 10000) / 10000;
}
