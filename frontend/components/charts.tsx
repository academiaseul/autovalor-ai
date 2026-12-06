"use client";
import { useEffect, useRef, useState } from "react";
import type { Segment } from "@/lib/api";
import { mm } from "@/lib/format";

function useSize<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [s, set] = useState({ w: 0, h: 0 });
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => set({ w: e.contentRect.width, h: e.contentRect.height }));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, s] as const;
}
const M = (v: number) => (v / 1e6).toLocaleString("es-CL", { maximumFractionDigits: 1 }) + " M";
const ticks = (lo: number, hi: number, n = 4) => Array.from({ length: n + 1 }, (_, i) => lo + ((hi - lo) * i) / n);

/** Median asking price by model year with the P25–P75 band. Optional marker for one car. */
export function SegmentChart({ years, mark }: { years: Segment[]; mark?: { year: number; price: number } }) {
  const [ref, { w: W, h: H }] = useSize<HTMLDivElement>();
  const m = { l: 52, r: 14, t: 16, b: 28 };
  const vals = years.flatMap((y) => [y.p25, y.p75]).concat(mark ? [mark.price] : []);
  const lo = Math.min(...vals) * 0.92, hi = Math.max(...vals) * 1.05;
  const y0 = years[0]?.model_year ?? 0, y1 = years[years.length - 1]?.model_year ?? 1;
  const x = (yr: number) => m.l + ((yr - y0) / Math.max(1, y1 - y0)) * (W - m.l - m.r);
  const y = (v: number) => m.t + ((hi - v) / (hi - lo)) * (H - m.t - m.b);
  const line = years.map((s, i) => `${i ? "L" : "M"}${x(s.model_year)},${y(s.median)}`).join("");
  const band = years.map((s, i) => `${i ? "L" : "M"}${x(s.model_year)},${y(s.p75)}`).join("") +
    [...years].reverse().map((s) => `L${x(s.model_year)},${y(s.p25)}`).join("") + "Z";
  return (
    <div ref={ref} className="relative min-h-[300px] flex-1">
      {W > 0 && years.length > 1 && (
        <svg className="absolute inset-0 h-full w-full" role="img" aria-label="Precio mediano publicado por año modelo">
          {ticks(lo, hi).map((t) => (<g key={t}><line x1={m.l} x2={W - m.r} y1={y(t)} y2={y(t)} stroke="rgb(var(--line))" />
            <text x={m.l - 8} y={y(t) + 4} textAnchor="end" className="fill-mute text-xs">{M(t)}</text></g>))}
          {years.map((s, i) => (W < 520 && i % 2 ? null :
            <text key={s.model_year} x={x(s.model_year)} y={H - 8} textAnchor="middle" className="fill-mute text-xs">{s.model_year}</text>))}
          <path d={band} fill="rgb(var(--acc))" opacity={0.14} />
          <path d={line} fill="none" stroke="rgb(var(--acc))" strokeWidth={2.5} strokeLinejoin="round" />
          {years.map((s) => <circle key={s.model_year} cx={x(s.model_year)} cy={y(s.median)} r={3.5} fill="rgb(var(--acc))"><title>{`${s.model_year}: mediana ${mm(s.median)} · ${s.n} autos`}</title></circle>)}
          {mark && (<g><circle cx={x(mark.year)} cy={y(mark.price)} r={6} fill="rgb(var(--ink))" />
            <text x={x(mark.year) + (x(mark.year) > W / 2 ? -10 : 10)} y={y(mark.price) - 10} textAnchor={x(mark.year) > W / 2 ? "end" : "start"}
              className="fill-ink text-xs font-semibold" style={{ paintOrder: "stroke", stroke: "rgb(var(--bg))", strokeWidth: 4 }}>Este auto</text></g>)}
        </svg>
      )}
    </div>
  );
}

/** Step chart of observed asking prices, with the current estimate as a dashed line. */
export function PriceHistoryChart({ points, estimate }: { points: { t: string; p: number }[]; estimate?: number }) {
  const [ref, { w: W, h: H }] = useSize<HTMLDivElement>();
  const m = { l: 52, r: 12, t: 16, b: 26 };
  const pts = points.map((p) => ({ t: new Date(p.t).getTime(), p: p.p }));
  const now = Date.now();
  const t0 = (pts[0]?.t ?? now) - 2 * 864e5;
  const vals = pts.map((p) => p.p).concat(estimate ? [estimate] : []);
  const lo = Math.min(...vals) * 0.97, hi = Math.max(...vals) * 1.02;
  const x = (t: number) => m.l + ((t - t0) / Math.max(1, now - t0)) * (W - m.l - m.r);
  const y = (v: number) => m.t + ((hi - v) / (hi - lo)) * (H - m.t - m.b);
  let d = pts.length ? `M${x(pts[0].t)},${y(pts[0].p)}` : "";
  for (let i = 1; i < pts.length; i++) d += `H${x(pts[i].t)}V${y(pts[i].p)}`;
  if (pts.length) d += `H${x(now)}`;
  const fmt = (t: number) => new Date(t).toLocaleDateString("es-CL", { day: "numeric", month: "short" });
  return (
    <div ref={ref} className="relative min-h-[200px]">
      {W > 0 && pts.length > 0 && (
        <svg className="absolute inset-0 h-full w-full" role="img" aria-label="Historial de precio">
          {[lo, (lo + hi) / 2, hi].map((t) => (<g key={t}><line x1={m.l} x2={W - m.r} y1={y(t)} y2={y(t)} stroke="rgb(var(--line))" />
            <text x={m.l - 6} y={y(t) + 4} textAnchor="end" className="fill-mute text-xs">{M(t)}</text></g>))}
          {estimate && (<g><line x1={m.l} x2={W - m.r} y1={y(estimate)} y2={y(estimate)} stroke="rgb(var(--acc))" strokeDasharray="4 4" />
            <text x={W - m.r} y={y(estimate) - 6} textAnchor="end" className="fill-acc text-xs">Valor estimado</text></g>)}
          <path d={d} fill="none" stroke="rgb(var(--ink))" strokeWidth={2.2} />
          {pts.map((p) => <circle key={p.t} cx={x(p.t)} cy={y(p.p)} r={3.5} fill="rgb(var(--ink))" />)}
          <text x={m.l} y={H - 6} className="fill-mute text-xs">{fmt(t0 + 2 * 864e5)}</text>
          <text x={W - m.r} y={H - 6} textAnchor="end" className="fill-mute text-xs">hoy</text>
        </svg>
      )}
    </div>
  );
}

/** Projected value for the next 3 years using the model's fitted depreciation and km rates. */
export function DepreciationChart({ est, p25, p75, annual, kmRate, kmPerYear = 14000 }:
  { est: number; p25: number; p75: number; annual: number; kmRate: number; kmPerYear?: number }) {
  const [ref, { w: W, h: H }] = useSize<HTMLDivElement>();
  const m = { l: 52, r: 16, t: 14, b: 26 };
  const f = (1 - annual) * Math.exp((-kmRate * kmPerYear) / 1e4);
  const T = [0, 1, 2, 3], yr = new Date().getFullYear();
  const lo = p25 * f ** 3 * 0.95, hi = p75 * 1.03;
  const x = (t: number) => m.l + (t / 3) * (W - m.l - m.r);
  const y = (v: number) => m.t + ((hi - v) / (hi - lo)) * (H - m.t - m.b);
  const band = T.map((t, i) => `${i ? "L" : "M"}${x(t)},${y(p75 * f ** t)}`).join("") + [...T].reverse().map((t) => `L${x(t)},${y(p25 * f ** t)}`).join("") + "Z";
  return (
    <div ref={ref} className="relative min-h-[200px]">
      {W > 0 && (
        <svg className="absolute inset-0 h-full w-full" role="img" aria-label="Pronóstico de depreciación a 3 años">
          {ticks(lo, hi, 3).map((t) => (<g key={t}><line x1={m.l} x2={W - m.r} y1={y(t)} y2={y(t)} stroke="rgb(var(--line))" />
            <text x={m.l - 6} y={y(t) + 4} textAnchor="end" className="fill-mute text-xs">{M(t)}</text></g>))}
          <path d={band} fill="rgb(var(--acc))" opacity={0.12} />
          <path d={T.map((t, i) => `${i ? "L" : "M"}${x(t)},${y(est * f ** t)}`).join("")} fill="none" stroke="rgb(var(--acc))" strokeWidth={2.5} />
          {T.map((t) => (<g key={t}><circle cx={x(t)} cy={y(est * f ** t)} r={3.5} fill="rgb(var(--acc))" />
            <text x={x(t)} y={H - 6} textAnchor={t === 0 ? "start" : t === 3 ? "end" : "middle"} className="fill-mute text-xs">{t === 0 ? "Hoy" : yr + t}</text></g>))}
        </svg>
      )}
    </div>
  );
}

export type MapPoint = { id: string; model: string; model_year: number; price: number; estimate: number; band: string | null; score: number | null };
const DOT: Record<string, [string, string]> = {
  exceptional: ["rgb(var(--good))", "Bajo mercado"], attractive: ["rgb(var(--good))", "Bajo mercado"],
  fair: ["rgb(var(--acc))", "Precio justo"], expensive: ["rgb(var(--warn))", "Sobre mercado"], poor: ["rgb(var(--warn))", "Sobre mercado"],
  risk_review: ["rgb(var(--bad))", "Señales de riesgo"], insufficient_data: ["rgb(var(--q))", "Datos insuficientes"],
};

/** Asking price (y) against estimated market value (x). The diagonal is "priced at market":
 *  dots below it are cheaper than comparable cars. Ranked deals are ringed and numbered. */
export function OpportunityScatter({ points, ranked }: { points: MapPoint[]; ranked: string[] }) {
  const [ref, { w: W, h: H }] = useSize<HTMLDivElement>();
  const m = { l: 56, r: 14, t: 14, b: 40 };
  const vals = points.flatMap((p) => [p.price, p.estimate]);
  const lo = Math.min(...vals) * 0.95, hi = Math.max(...vals) * 1.03;
  const x = (v: number) => m.l + ((v - lo) / (hi - lo)) * (W - m.l - m.r);
  const y = (v: number) => m.t + ((hi - v) / (hi - lo)) * (H - m.t - m.b);
  const rank = new Map(ranked.map((id, i) => [id, i + 1]));
  const order = [...points].sort((a, b) => (rank.has(a.id) ? 1 : 0) - (rank.has(b.id) ? 1 : 0));
  const legend = [...new Map(points.map((p) => DOT[p.band ?? "insufficient_data"] ?? DOT.insufficient_data).map((d) => [d[1], d[0]]))];
  return (
    <div>
      <div ref={ref} className="relative h-[clamp(320px,52vh,520px)]">
        {W > 0 && points.length > 0 && (
          <svg className="absolute inset-0 h-full w-full" role="img" aria-label={`Precio publicado frente a valor de mercado estimado de ${points.length} autos`}>
            {ticks(lo, hi).map((t) => (<g key={t}>
              <line x1={m.l} x2={W - m.r} y1={y(t)} y2={y(t)} stroke="rgb(var(--line))" />
              <text x={m.l - 8} y={y(t) + 4} textAnchor="end" className="fill-mute text-xs">{M(t)}</text>
              <text x={x(t)} y={H - 22} textAnchor={t === hi ? "end" : t === lo ? "start" : "middle"} className="fill-mute text-xs">{M(t)}</text></g>))}
            <text x={(W + m.l) / 2} y={H - 4} textAnchor="middle" className="fill-mute text-xs">Valor de mercado estimado →</text>
            <path d={`M${x(lo)},${y(lo)}L${x(hi)},${y(hi)}L${x(hi)},${y(lo)}Z`} fill="rgb(var(--good))" opacity={0.06} />
            <line x1={x(lo)} y1={y(lo)} x2={x(hi)} y2={y(hi)} stroke="rgb(var(--ink))" strokeDasharray="5 4" opacity={0.6} />
            <text x={x(hi) - 6} y={y(hi) + 16} textAnchor="end" className="fill-ink text-xs" style={{ paintOrder: "stroke", stroke: "rgb(var(--bg))", strokeWidth: 4 }}>Precio = valor de mercado</text>
            <text x={x(hi) - 6} y={y(lo) - 8} textAnchor="end" className="fill-good text-xs font-semibold">Más barato que el mercado</text>
            {order.map((p) => {
              const r = rank.get(p.id), [c] = DOT[p.band ?? "insufficient_data"] ?? DOT.insufficient_data;
              return (
                <a key={p.id} href={`/auto/${p.id}`}>
                  <title>{`${r ? `#${r} · ` : ""}${p.model} ${p.model_year}: publicado ${mm(p.price)}, valor ${mm(p.estimate)}`}</title>
                  {r ? (<g><circle cx={x(p.estimate)} cy={y(p.price)} r={11} fill="rgb(var(--bg))" stroke="rgb(var(--good))" strokeWidth={2.5} />
                    <text x={x(p.estimate)} y={y(p.price) + 4} textAnchor="middle" className="fill-ink text-[11px] font-bold">{r}</text></g>)
                    : <circle cx={x(p.estimate)} cy={y(p.price)} r={3.2} fill={c} opacity={0.55} />}
                </a>
              );
            })}
          </svg>
        )}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-mute">
        {legend.map(([t, c]) => <span key={t} className="flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: c }} />{t}</span>)}
        <span className="flex items-center gap-1.5"><i className="inline-block h-3.5 w-3.5 rounded-full border-[2.5px] border-good" />Mejores oportunidades (número = ranking)</span>
      </div>
    </div>
  );
}
