import Link from "next/link";
import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { api, ApiError, type ListingDetail } from "@/lib/api";
import { clp, km, mm, FUEL, TRANS, SIGNAL } from "@/lib/format";
import { summary } from "@/lib/summary";
import { DepreciationChart, PriceHistoryChart, SegmentChart } from "@/components/charts";
import { CompareBar, CompareButton } from "@/components/compare";
import { CarIcon, DeviationChip, ProvenanceBadge, RangeBar, ScoreDial } from "@/components/ui";

export const dynamic = "force-dynamic";
type P = { params: Promise<{ id: string }> };

async function load(id: string): Promise<ListingDetail> {
  try { return await api.listing(id); } catch (e) { if (e instanceof ApiError && e.status === 404) notFound(); throw e; }
}
export async function generateMetadata({ params }: P): Promise<Metadata> {
  const l = await load((await params).id);
  return { title: `${l.make} ${l.model} ${l.model_year} · ${clp(l.price.amount)}` };
}

const COMP_LABEL: Record<string, [string, number]> = {
  price: ["Precio vs. valor estimado", 40], mileage: ["Kilometraje vs. comparables", 10], owners: ["Dueños", 5],
  history: ["Historial y estado", 10], demand: ["Demanda del segmento", 10], dynamics: ["Rebajas y antigüedad del aviso", 10],
  reliability: ["Confiabilidad de los datos", 15],
};

export default async function Auto({ params }: P) {
  const { id } = await params;
  const l = await load(id);
  const models = await api.models();
  const modelId = models.items.find((m) => m.model === l.model && m.make === l.make)?.id;
  const [hist, comps, segs] = await Promise.all([
    api.priceHistory(id), api.comparables(id),
    modelId ? api.segments(modelId) : Promise.resolve({ years: [], depreciation: null }),
  ]);
  const v = l.valuation, o = l.opportunity;
  const flags: [string, string][] = [];
  o?.signals.forEach((s) => flags.push(["r", SIGNAL[s] ?? s]));
  if (l.history_status === "not_checked") flags.push(["w", "Historial no verificado: dueños, prendas y multas se muestran solo si el vendedor los declaró"]);
  if (l.accident_reported) flags.push(["r", "El informe de historial registra un siniestro"]);
  if (l.days_on_market > 60) flags.push(["w", `Lleva ${l.days_on_market} días publicado: hay margen para negociar`]);
  if (v && v.confidence < 50) flags.push(["w", `Confianza de la valoración baja (${v.confidence}/100): pocos comparables o mucha dispersión`]);
  if (!flags.length) flags.push(["o", "Sin señales de riesgo en los datos disponibles"]);
  const FLAG = { r: "bg-bad/10 text-bad", w: "bg-warn/10 text-warn", o: "bg-good/10 text-good" } as Record<string, string>;
  const cuts = hist.prices.length - 1;
  const spec: [string, React.ReactNode][] = [
    ["Versión", l.version ?? "—"], ["Año modelo", l.model_year], ["Motor", `${l.engine_cc ? (l.engine_cc / 1000).toFixed(1).replace(".", ",") + " L · " : ""}${FUEL[l.fuel ?? ""] ?? "—"}`],
    ["Transmisión", TRANS[l.transmission ?? ""] ?? "—"], ["Tracción", l.drivetrain?.toUpperCase() ?? "—"], ["Color", l.color ?? "—"],
    ["Kilometraje", <span key="k" className="num">{km(l.mileage_km)} <ProvenanceBadge p={l.mileage_provenance} /></span>],
    ["Dueños", <span key="o">{l.owners ?? "—"} <ProvenanceBadge p={l.owners_provenance} /></span>],
    ["Historial", l.history_status === "verified_clean" ? <span key="h">Sin siniestros <ProvenanceBadge p="verified" /></span> : l.history_status === "verified_issues" ? <span key="h">Con observaciones <ProvenanceBadge p="verified" /></span> : <ProvenanceBadge key="h" p="unavailable" />],
    ["Vendedor", l.seller_kind === "dealer" ? l.dealer_name ?? "Automotora" : "Particular"],
    ["Ubicación", [l.commune, l.region_name].filter(Boolean).join(", ")],
    ["Fuentes", <span key="s">{l.sources.join(", ")}{l.url ? <> · <a href={l.url} target="_blank" rel="noopener noreferrer">aviso original</a></> : null}</span>],
  ];
  return (
    <>
      <p className="mb-2.5 text-sm"><Link href="/buscar">← Volver a resultados</Link></p>
      {l.synthetic && <p className="mb-3 rounded-lg bg-warn/10 px-3 py-1.5 text-[13px] text-warn">Aviso sintético de demostración.</p>}
      <div className="mb-4 grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
        <div className="relative grid aspect-[16/10] place-items-center overflow-hidden rounded-xl bg-panel">
          <CarIcon body={l.body} />
          <p className="absolute bottom-2 left-3 text-xs text-mute">Fotos no disponibles: la licencia de la fuente no permite almacenarlas ({l.photo_count} en el aviso)</p>
        </div>
        <section className="card">
          <div className="flex items-start justify-between gap-3">
            <div><h1 className="text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">{l.make} {l.model} {l.model_year}</h1>
              <p className="mt-1 text-mute">{l.version} · <span className="num">{km(l.mileage_km)}</span> · {l.commune}</p></div>
            {o && <ScoreDial o={o} size={60} />}
          </div>
          <div className="mt-3.5 flex flex-wrap items-end gap-x-6 gap-y-2">
            <div><div className="text-[13px] text-mute">Precio publicado</div><div className="num font-display text-[clamp(30px,4vw,44px)] font-bold leading-none">{clp(l.price.amount)}</div></div>
            {v && <div><div className="text-[13px] text-mute">Valor de mercado estimado</div><div className="num font-display text-[clamp(30px,4vw,44px)] font-bold leading-none text-acc">{clp(v.estimate.amount)}</div></div>}
            {v && <div><DeviationChip d={v.deviation_pct} /><div className="mt-1 text-[13px] text-mute">Confianza {v.confidence}/100 · {v.comparables} comparables</div></div>}
          </div>
          {v ? <RangeBar price={l.price.amount} v={v} /> : <p className="mt-3 rounded-lg bg-panel p-3 text-mute">Datos insuficientes para estimar un valor (menos de 5 comparables).</p>}
          <p className="mb-3 mt-2 text-[13px] text-mute">Estimación basada en precios de publicación de autos comparables. No es un precio de transacción confirmado.</p>
          <div className="flex flex-wrap gap-2"><CompareButton id={l.id} full /><Link className="btn-o" href={`/valorar?make=${encodeURIComponent(l.make)}&model=${encodeURIComponent(l.model)}&year=${l.model_year}`}>Valorar uno similar</Link></div>
        </section>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <section className="card">
          <h2 className="mb-2.5 text-[19px] font-semibold">Resumen</h2>
          <div className="rounded-r-xl border-l-[3px] border-acc bg-acc/10 px-4 py-3.5">{summary(l).map((t) => <p key={t} className="mb-2 last:mb-0">{t}</p>)}</div>
          <p className="mt-2 text-[13px] text-mute">Generado solo con los datos del motor de valoración y del aviso.</p>
        </section>
        {o?.components && (
          <section className="card">
            <h2 className="mb-2.5 text-[19px] font-semibold">Puntaje {o.score}/100: {o.label}</h2>
            {Object.entries(COMP_LABEL).map(([k, [t, w]]) => { const val = o.components![k] ?? 0; return (
              <div key={k} className="grid grid-cols-[minmax(0,13em)_minmax(0,1fr)_2.5em] items-center gap-2.5 py-1 text-[13px]">
                <span>{t} <span className="text-mute">{w} %</span></span>
                <span className="h-3 overflow-hidden rounded-sm bg-panel"><i className="block h-full rounded-sm" style={{ width: `${val}%`, background: val >= 65 ? "rgb(var(--good))" : val >= 45 ? "rgb(var(--acc))" : "rgb(var(--warn))" }} /></span>
                <span className="num text-right">{Math.round(val)}</span></div>); })}
            <p className="mt-2 text-[13px] text-mute">Riesgo de fraude (separado del puntaje): <b className={o.fraud_risk >= 50 ? "text-bad" : o.fraud_risk >= 20 ? "text-warn" : "text-good"}>{o.fraud_risk}/100</b></p>
          </section>
        )}
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-3">
        <section className="card">
          <h2 className="mb-2.5 text-[19px] font-semibold">Indicadores de riesgo</h2>
          {flags.map(([k, t]) => <div key={t} className={`mb-1.5 rounded-lg px-2.5 py-2 text-sm ${FLAG[k]}`}>{t}</div>)}
          {o?.negotiation && <><h3 className="mt-3.5 text-[15px] font-semibold">Rango de negociación sugerido</h3><div className="num font-display text-2xl font-bold">{o.negotiation[0] >= o.negotiation[1] ? `${mm(o.negotiation[0])} (precio publicado)` : `${mm(o.negotiation[0])} – ${mm(o.negotiation[1])}`}</div></>}
        </section>
        <section className="card">
          <h2 className="mb-2.5 text-[19px] font-semibold">Historial de precio</h2>
          <PriceHistoryChart points={hist.prices.map((p) => ({ t: p.observed_at, p: p.price }))} estimate={v?.estimate.amount} />
          <p className="mt-1.5 text-[13px] text-mute">{cuts > 0 ? `${cuts} ${cuts === 1 ? "cambio" : "cambios"} de precio desde ${clp(hist.prices[0].price)}` : "Sin cambios de precio"} · {l.days_on_market} días publicado</p>
        </section>
        <section className="card">
          <h2 className="mb-2.5 text-[19px] font-semibold">Pronóstico de depreciación</h2>
          {v && segs.depreciation ? <DepreciationChart est={v.estimate.amount} p25={v.p25?.amount ?? v.estimate.amount} p75={v.p75?.amount ?? v.estimate.amount} annual={segs.depreciation.annual_rate} kmRate={segs.depreciation.km_rate_10k} />
            : <p className="text-mute">Sin curva ajustada para este modelo.</p>}
          {segs.depreciation && <p className="mt-1.5 text-[13px] text-mute">Tasa ajustada del modelo {(segs.depreciation.annual_rate * 100).toFixed(1).replace(".", ",")} % anual + 14.000 km/año. Banda = rango central actual.</p>}
        </section>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <section className="card">
          <h2 className="mb-2.5 text-[19px] font-semibold">Especificaciones y origen de cada dato</h2>
          <dl className="grid gap-x-5 sm:grid-cols-2">{spec.map(([k, val]) => (
            <div key={k} className="flex flex-wrap items-center justify-between gap-2 border-b border-line py-2 text-sm"><dt className="text-mute">{k}</dt><dd className="m-0 text-right font-semibold">{val}</dd></div>))}</dl>
        </section>
        <section className="card flex flex-col">
          <h2 className="text-[19px] font-semibold">Dónde se ubica en el mercado de {l.model}</h2>
          <p className="mb-2 text-[13px] text-mute">Mediana y rango central por año modelo; el punto es este auto.</p>
          <SegmentChart years={segs.years} mark={{ year: l.model_year, price: l.price.amount }} />
        </section>
      </div>
      <section className="card mt-4">
        <h2 className="text-[19px] font-semibold">Comparables con mayor peso</h2>
        <p className="mb-2 text-[13px] text-mute">Cada precio se ajusta al año, kilometraje, versión y región de este auto antes de calcular la mediana ponderada.</p>
        <div className="overflow-x-auto"><table className="w-full border-collapse text-sm">
          <thead><tr><th>Auto</th><th className="text-right">Km</th><th className="text-right">Publicado</th><th className="text-right">Aj. año</th><th className="text-right">Aj. km</th><th className="text-right">Aj. versión</th><th className="text-right">Aj. región</th><th className="text-right">Ajustado</th><th className="text-right">Peso</th></tr></thead>
          <tbody>{comps.items.slice(0, 8).map((c) => (
            <tr key={c.id}><td><Link href={`/auto/${c.id}`}>{c.model} {c.model_year}</Link> <span className="text-[13px] text-mute">{c.version}</span></td>
              <td className="num text-right">{km(c.mileage_km)}</td><td className="num text-right">{clp(c.raw_price)}</td>
              {(["year", "km", "version", "region"] as const).map((f) => <td key={f} className="num text-right">×{(c.adjustments[f] ?? 1).toFixed(3).replace(".", ",")}</td>)}
              <td className="num text-right font-semibold">{clp(c.adjusted_price)}</td><td className="num text-right">{c.weight.toFixed(2).replace(".", ",")}</td></tr>))}
          </tbody></table></div>
      </section>
      <CompareBar />
    </>
  );
}
