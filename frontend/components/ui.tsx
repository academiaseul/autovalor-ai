import { BAND_COLOR, PROV, pct, mm } from "@/lib/format";
import type { Listing, Opportunity, Provenance } from "@/lib/api";

export function DeviationChip({ d }: { d: number | null | undefined }) {
  if (d == null) return <span className="rounded-md bg-panel px-2 py-0.5 text-[13px] font-semibold text-mute">Sin valoración</span>;
  if (d <= -3) return <span className="num rounded-md bg-good/10 px-2 py-0.5 text-[13px] font-semibold text-good">{pct(d)} bajo mercado</span>;
  if (d >= 3) return <span className="num rounded-md bg-bad/10 px-2 py-0.5 text-[13px] font-semibold text-bad">{pct(d)} sobre mercado</span>;
  return <span className="num rounded-md bg-panel px-2 py-0.5 text-[13px] font-semibold text-mute">{pct(d)} en línea</span>;
}

const PROV_CLS: Record<string, string> = { verified: "text-good", seller_declared: "text-warn", inferred: "text-acc", unavailable: "text-mute" };
export function ProvenanceBadge({ p }: { p: Provenance | string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full bg-panel px-2 py-0.5 text-xs ${PROV_CLS[p] ?? "text-mute"}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />{PROV[p] ?? p}
    </span>
  );
}

export function ScoreDial({ o, size = 52 }: { o: Opportunity; size?: number }) {
  const c = BAND_COLOR[o.band] ?? "rgb(var(--q))";
  return (
    <div className="relative grid flex-none place-items-center rounded-full" title={`Puntaje de oportunidad ${o.score}/100`}
      style={{ width: size, height: size, background: `conic-gradient(${c} ${o.score}%, rgb(var(--panel)) 0)` }}>
      <div className="absolute inset-[5px] rounded-full bg-bg" />
      <b className="num relative font-display text-base">{o.score}</b>
    </div>
  );
}

export function Owners({ l }: { l: Pick<Listing, "owners" | "owners_provenance"> }) {
  if (l.owners == null) return <span className="text-mute">Dueños: no disponible</span>;
  return <span>{l.owners} {l.owners === 1 ? "dueño" : "dueños"} <ProvenanceBadge p={l.owners_provenance} /></span>;
}

export function RangeBar({ price, v }: { price: number; v: NonNullable<Listing["valuation"]> }) {
  const p10 = v.p10?.amount ?? v.estimate.amount, p90 = v.p90?.amount ?? v.estimate.amount;
  const p25 = v.p25?.amount ?? p10, p75 = v.p75?.amount ?? p90, est = v.estimate.amount;
  const lo = Math.min(p10, price) * 0.97, hi = Math.max(p90, price) * 1.03;
  const P = (x: number) => `${((x - lo) / (hi - lo)) * 100}%`;
  const C = (x: number) => { const f = (x - lo) / (hi - lo); return f < 0.18 ? "translate-x-0" : f > 0.82 ? "-translate-x-full" : "-translate-x-1/2"; };
  const W = (a: number, b: number) => `${((b - a) / (hi - lo)) * 100}%`;
  return (
    <div>
      <div className="relative my-2 h-16" role="img" aria-label={`Publicado ${mm(price)}, valor estimado ${mm(est)}, rango central ${mm(p25)} a ${mm(p75)}`}>
        <div className="absolute inset-x-0 top-[26px] h-2.5 rounded bg-panel" />
        <div className="absolute top-[29px] h-1 bg-acc/25" style={{ left: P(p10), width: W(p10, p90) }} />
        <div className="absolute top-[26px] h-2.5 rounded bg-acc/40" style={{ left: P(p25), width: W(p25, p75) }} />
        <div className="absolute top-[18px] h-[26px] w-0.5 bg-acc" style={{ left: P(est) }} />
        <div className="absolute top-[18px] h-[26px] w-[3px] bg-ink" style={{ left: P(price) }} />
        <span className={`num absolute top-0 whitespace-nowrap text-xs font-semibold ${C(price)}`} style={{ left: P(price) }}>Publicado {mm(price)}</span>
        <span className={`num absolute top-[46px] whitespace-nowrap text-xs text-mute ${C(est)}`} style={{ left: P(est) }}>Estimado {mm(est)}</span>
      </div>
      <div className="flex flex-wrap justify-between gap-2 text-[13px] text-mute">
        <span>Rango central (P25–P75): <b className="num text-ink">{mm(p25)} – {mm(p75)}</b></span>
        <span>Rango amplio (P10–P90): <span className="num">{mm(p10)} – {mm(p90)}</span></span>
      </div>
    </div>
  );
}

export function HBars({ rows, color }: { rows: [string, number][]; color?: string }) {
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return (
    <div className="grid gap-1">
      {rows.map(([k, v]) => (
        <div key={k} className="grid grid-cols-[7.5em_minmax(0,1fr)_3.5em] items-center gap-2.5 text-[13px]">
          <span className="truncate">{k}</span>
          <span className="h-3 overflow-hidden rounded-sm bg-panel"><i className="block h-full rounded-sm" style={{ width: `${(v / max) * 100}%`, background: color ?? "rgb(var(--acc))" }} /></span>
          <span className="num text-right">{v.toLocaleString("es-CL")}</span>
        </div>
      ))}
    </div>
  );
}

export function CarIcon({ body }: { body?: string | null }) {
  const b = (body ?? "").toLowerCase();
  const d = b === "pickup"
    ? "M8 62 L8 46 Q10 40 18 39 L44 37 L58 22 Q62 19 70 19 L104 19 Q110 19 112 26 L114 38 L188 38 Q194 38 194 46 L194 62 Z"
    : b === "hatchback"
    ? "M14 62 L12 48 Q14 40 26 38 L52 34 L76 18 Q82 15 92 15 L138 16 Q150 17 160 30 L172 44 Q180 46 180 54 L180 62 Z"
    : "M10 62 L9 46 Q11 39 22 37 L50 33 L72 17 Q78 13 88 13 L150 13 Q162 14 168 24 L182 38 Q192 40 192 50 L192 62 Z";
  const w = b === "hatchback" ? [48, 150] : [50, 160];
  return (
    <svg viewBox="0 0 200 80" aria-hidden className="w-[88%]">
      <ellipse cx="100" cy="72" rx="92" ry="5" fill="currentColor" opacity=".08" />
      <path d={d} fill="rgb(var(--q))" />
      {w.map((x) => (<g key={x}><circle cx={x} cy="62" r="13" fill="rgb(var(--ink))" /><circle cx={x} cy="62" r="6" fill="rgb(var(--panel))" /></g>))}
    </svg>
  );
}

export function SyntheticNote({ show }: { show: boolean }) {
  if (!show) return null;
  return <p className="text-xs text-warn">Incluye datos sintéticos de demostración.</p>;
}
