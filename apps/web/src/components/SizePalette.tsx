import { DEFAULT_PALETTE } from "../lib/palette";
import { parseTag, sizeLabel, sqftPerLf } from "../lib/takeoff-calculator";
import type { MaterialPath } from "../lib/types";

interface Props {
  activeTag: string;
  onSelect: (tag: string) => void;
  materialPath: MaterialPath;
  onMaterialPath: (path: MaterialPath) => void;
  allowanceIn: number;
  customTag: string;
  onCustomTag: (tag: string) => void;
}

export function SizePalette(props: Props) {
  return (
    <section className="panel">
      <header>Size palette</header>
      <p className="muted">Keys 1–9 swap the active size. Never reach for the mouse mid-run.</p>
      <div className="path-toggle">
        <button
          type="button"
          className={props.materialPath === "blanket" ? "on" : ""}
          onClick={() => props.onMaterialPath("blanket")}
        >
          Blanket · CALC1
        </button>
        <button
          type="button"
          className={props.materialPath === "board" ? "on" : ""}
          onClick={() => props.onMaterialPath("board")}
        >
          Board · calc2
        </button>
      </div>
      <ul className="palette">
        {DEFAULT_PALETTE.map((entry) => {
          let factor = "";
          try {
            factor = sqftPerLf(parseTag(entry.tag), props.allowanceIn).toFixed(2);
          } catch {
            factor = "—";
          }
          return (
            <li key={entry.tag}>
              <button
                type="button"
                className={props.activeTag === entry.tag ? "active" : ""}
                onClick={() => props.onSelect(entry.tag)}
              >
                {entry.shortcut ? <kbd>{entry.shortcut}</kbd> : <span className="kbd-spacer" />}
                <span>{entry.tag}</span>
                <span className="factor">{factor} SF/LF</span>
              </button>
            </li>
          );
        })}
      </ul>
      <form
        className="custom-size"
        onSubmit={(e) => {
          e.preventDefault();
          try {
            const size = parseTag(props.customTag);
            props.onSelect(sizeLabel(size));
          } catch {
            /* leave the field for the user to fix */
          }
        }}
      >
        <label>
          Custom
          <input
            value={props.customTag}
            onChange={(e) => props.onCustomTag(e.target.value)}
            placeholder='24x12 or 14" RD'
          />
        </label>
        <button type="submit">Use</button>
      </form>
    </section>
  );
}
