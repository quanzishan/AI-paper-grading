import fs from "node:fs/promises";
import path from "node:path";

const outputDir = path.resolve("outputs");
const outputPath = path.join(outputDir, "simulated_cell_response_data.csv");

let seed = 20260709;
function random() {
  seed = (seed * 1664525 + 1013904223) >>> 0;
  return seed / 2 ** 32;
}

function normal(mean = 0, sd = 1) {
  const u1 = Math.max(random(), 1e-12);
  const u2 = random();
  const z = Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
  return mean + sd * z;
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function csvEscape(value) {
  if (value === null || value === undefined) return "";
  const text = String(value);
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

const groups = [
  { group: "Control", dose: 0, effect: 0.00 },
  { group: "LowDose", dose: 1, effect: 0.18 },
  { group: "MidDose", dose: 5, effect: 0.42 },
  { group: "HighDose", dose: 10, effect: 0.68 },
];
const timePoints = [0, 6, 12, 24, 48, 72];
const batches = ["Batch_A", "Batch_B", "Batch_C"];

const rows = [];
let sampleIndex = 1;

for (const batch of batches) {
  const batchShift = normal(0, 2.2);
  for (const condition of groups) {
    for (const timeH of timePoints) {
      for (let replicate = 1; replicate <= 4; replicate += 1) {
        const timeResponse = 1 - Math.exp(-timeH / 28);
        const response = condition.effect * timeResponse;
        const viability = clamp(96 - response * 42 + batchShift + normal(0, 3.6), 25, 105);
        const markerExpression = clamp(1.02 + response * 3.15 + batchShift * 0.015 + normal(0, 0.22), 0.45, 4.5);
        const cytokine = clamp(28 + response * 185 + batchShift * 1.3 + normal(0, 12), 5, 260);
        const flag = Math.abs(viability - (96 - response * 42)) > 8.5 ? "check" : "";

        rows.push({
          sample_id: `S${String(sampleIndex).padStart(3, "0")}`,
          experiment_id: "EXP_SIM_001",
          batch,
          group: condition.group,
          treatment_dose_uM: condition.dose,
          time_h: timeH,
          replicate,
          viability_percent: viability.toFixed(2),
          marker_expression_au: markerExpression.toFixed(3),
          cytokine_pg_mL: cytokine.toFixed(2),
          qc_flag: flag,
        });
        sampleIndex += 1;
      }
    }
  }
}

const headers = [
  "sample_id",
  "experiment_id",
  "batch",
  "group",
  "treatment_dose_uM",
  "time_h",
  "replicate",
  "viability_percent",
  "marker_expression_au",
  "cytokine_pg_mL",
  "qc_flag",
];

const csv = [
  headers.join(","),
  ...rows.map((row) => headers.map((header) => csvEscape(row[header])).join(",")),
].join("\n");

await fs.mkdir(outputDir, { recursive: true });
await fs.writeFile(outputPath, `${csv}\n`, "utf8");

console.log(JSON.stringify({ outputPath, rows: rows.length, seed: 20260709 }, null, 2));
