// Small shared UI pieces.
import type { Layer } from "../api";
import { level, sortLayers } from "../format";

export function Score({ value }: { value: number | null | undefined }) {
  const lv = level(value);
  return <span className={`score score-${lv}`}>{value == null ? "–" : Math.round(value)}</span>;
}

export function ScoreBar({ value }: { value: number | null | undefined }) {
  const v = Math.max(0, Math.min(100, value ?? 0));
  return (
    <div className="scorebar">
      <div className={`scorebar-fill score-bg-${level(value)}`} style={{ width: `${v}%` }} />
    </div>
  );
}

export function LayerChip({ layer }: { layer: Layer }) {
  return <span className={`layer layer-${layer}`}>{layer}</span>;
}

export function LayerChips({ layers }: { layers: Layer[] }) {
  return (
    <span className="layers">
      {sortLayers(layers).map((l) => <LayerChip key={l} layer={l} />)}
    </span>
  );
}

export function Panel({ title, right, children, className = "" }: {
  title: string; right?: React.ReactNode; children: React.ReactNode; className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <header className="panel-head">
        <h2>{title}</h2>
        {right}
      </header>
      <div className="panel-body">{children}</div>
    </section>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="empty">{children}</div>;
}
