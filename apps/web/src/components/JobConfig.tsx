import type { Adhesive, JobConfig } from "../lib/types";
import { assertNever } from "../lib/types";

interface Props {
  job: JobConfig;
  onChange: (job: JobConfig) => void;
  apiStatus: "unknown" | "up" | "down";
}

const ADHESIVES: Adhesive[] = ["fsk_tape", "wire_banding", "mastic"];

export function JobConfigPanel(props: Props) {
  const set = <K extends keyof JobConfig>(key: K, value: JobConfig[K]) => {
    props.onChange({ ...props.job, [key]: value });
  };

  return (
    <section className="panel">
      <header>Job Config</header>
      <p className="muted">
        Rates stay on this machine. The repo never ships production prices — fill these from your
        Job_Config sheet.
      </p>
      <label>
        Job name
        <input value={props.job.name} onChange={(e) => set("name", e.target.value)} />
      </label>
      <label>
        Location
        <input value={props.job.location} onChange={(e) => set("location", e.target.value)} />
      </label>
      <label>
        Contractor
        <input value={props.job.contractor} onChange={(e) => set("contractor", e.target.value)} />
      </label>
      <label>
        Estimator
        <input value={props.job.estimator} onChange={(e) => set("estimator", e.target.value)} />
      </label>
      <label>
        Date
        <input type="date" value={props.job.date} onChange={(e) => set("date", e.target.value)} />
      </label>
      <label>
        Adhesive
        <select
          value={props.job.adhesive}
          onChange={(e) => set("adhesive", e.target.value as Adhesive)}
        >
          {ADHESIVES.map((a) => (
            <option key={a} value={a}>
              {adhesiveLabel(a)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Travel hours from Athens
        <input
          type="number"
          min={0}
          step="0.25"
          value={props.job.travelHours}
          onChange={(e) => set("travelHours", Number(e.target.value))}
        />
      </label>
      {ADHESIVES.map((a) => (
        <label key={a}>
          {adhesiveLabel(a)} $/roll
          <input
            type="number"
            min={0}
            step="1"
            value={props.job.adhesivePrices[a] || ""}
            placeholder="from your book"
            onChange={(e) =>
              props.onChange({
                ...props.job,
                adhesivePrices: {
                  ...props.job.adhesivePrices,
                  [a]: Number(e.target.value) || 0,
                },
              })
            }
          />
        </label>
      ))}
      <label>
        Board $/SQFT
        <input
          type="number"
          min={0}
          step="0.01"
          value={props.job.boardPerSqft || ""}
          placeholder="from your book"
          onChange={(e) => set("boardPerSqft", Number(e.target.value) || 0)}
        />
      </label>
      <p className={`api-pill ${props.apiStatus}`}>
        API {props.apiStatus === "up" ? "connected :8787" : props.apiStatus === "down" ? "offline — localStorage only" : "checking…"}
      </p>
    </section>
  );
}

function adhesiveLabel(a: Adhesive): string {
  switch (a) {
    case "fsk_tape":
      return "FSK tape";
    case "wire_banding":
      return "Wire banding";
    case "mastic":
      return "Mastic";
    default:
      return assertNever(a);
  }
}
