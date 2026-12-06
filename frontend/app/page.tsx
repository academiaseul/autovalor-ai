import Link from "next/link";
import { api } from "@/lib/api";
import { clp, km, mm, pct } from "@/lib/format";
import { SegmentChart } from "@/components/charts";
import { DeviationChip, HBars, ScoreDial } from "@/components/ui";

export const dynamic = "force-dynamic";

export default async function Mercado({ searchParams }: { searchParams: Promise<{ modelo?: string }> }) {
  const sp = await searchParams;
  const [ov, opp, cuts, models, dep] = await Promise.all([
    api.overview(), api.opportunities(30, 6), api.priceCuts(6), api.models(), api.depreciation(),
  ]);
  const model = models.items.find((m) => String(m.id) === sp.modelo) ?? models.items.find((m) => m.model === "RAV4") ?? models.items[0];
  const seg = await api.segments(model.id);
  const k = ov.kpis as Record<string, number>;
  const rate = seg.depreciation?.annual_rate;
  const last = seg.years[seg.years.length - 1], first = seg.years[0];
  return (
    <>
      {ov.kpis.includes_synthetic && <p className="-mx-[max(3vw,16px)] -mt-5 mb-5 bg-warn/10 px-[max(3vw,16px)] py-1.5 text-center text-[13px] text-warn">Este entorno usa datos sintéticos de demostración: precios, avisos y fuentes son ficticios.</p>}
      <div className="mb-4">
        <h1 className="text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">Mercado de usados: {k.active_cars.toLocaleString("es-CL")} autos únicos en venta</h1>
        <p className="mt-1.5 max-w-[70ch] text-mute">{k.active_listings.toLocaleString("es-CL")} avisos activos; {(k.active_listings - k.active_cars).toLocaleString("es-CL")} eran el mismo auto publicado en más de una fuente y se cuentan una sola vez.</p>
      </div>
      <div className="mb-4 grid grid-cols-[repeat(auto-fit,minmax(10.5em,1fr))] gap-px overflow-hidden rounded-xl border border-line bg-line">
        {[[k.active_cars.toLocaleString("es-CL"), "Autos únicos activos"], [mm(k.median_price), "Mediana precio publicado"],
          [k.new_7d, "Nuevos en 7 días"], [k.with_price_cut, "Con rebaja de precio"], [k.opportunities, "Oportunidades (puntaje ≥ 75)"],
          [k.risk_listings, "Con señales de riesgo"]].map(([v, t], i) => (
          <div key={String(t)} className="bg-bg px-4 py-3.5"><b className={`num block font-display text-[clamp(22px,2.4vw,28px)] ${i === 5 ? "text-bad" : ""}`}>{v}</b><span className="text-[13px] text-mute">{t}</span></div>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <section className="card flex flex-col">
          <h2 className="text-[19px] font-semibold">{model.make} {model.model}: {first && last ? `de ${mm(first.median)} (${first.model_year}) a ${mm(last.median)} (${last.model_year})` : "sin datos"}</h2>
          <p className="mt-1 text-[13px] text-mute">Mediana y rango central del precio publicado por año modelo. {rate ? `Depreciación ajustada: ${pct(-rate * 100)} por año (${seg.depreciation?.n_obs} autos).` : ""}</p>
          <div className="my-3 flex flex-wrap gap-1.5" role="group" aria-label="Modelo">
            {models.items.map((m) => (
              <Link key={m.id} href={`/?modelo=${m.id}`} scroll={false} aria-current={m.id === model.id ? "true" : undefined}
                className={`min-h-[34px] rounded-full border px-3 py-1.5 text-[13px] no-underline ${m.id === model.id ? "border-ink bg-ink text-bg" : "border-line text-ink"}`}>{m.model}</Link>
            ))}
          </div>
          <SegmentChart years={seg.years} />
        </section>
        <section className="card">
          <h2 className="text-[19px] font-semibold">Mejores oportunidades</h2>
          <p className="mb-2 text-[13px] text-mute">Puntaje ≥ 75 y sin señales de riesgo, publicadas en los últimos 30 días. <Link href="/oportunidades">Ver gráfico y precios de compra y venta →</Link></p>
          {opp.items.length === 0 && <p className="text-mute">Sin oportunidades en este período.</p>}
          {opp.items.map((l) => (
            <Link key={l.id} href={`/auto/${l.id}`} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-line py-2.5 text-ink no-underline last:border-0">
              <div><b>{l.make} {l.model} {l.model_year}</b><div className="text-[13px] text-mute"><span className="num">{clp(l.price.amount)}</span> · <span className="num">{km(l.mileage_km)}</span> · {l.region}</div></div>
              <div className="flex items-center gap-2.5"><DeviationChip d={l.valuation?.deviation_pct} />{l.opportunity && <ScoreDial o={l.opportunity} />}</div>
            </Link>
          ))}
        </section>
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-3">
        <section className="card">
          <h2 className="mb-2 text-[19px] font-semibold">Mayores rebajas</h2>
          {cuts.items.map((l) => (
            <Link key={l.id} href={`/auto/${l.id}`} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-line py-2.5 text-ink no-underline last:border-0">
              <div><b>{l.make} {l.model} {l.model_year}</b><div className="num text-[13px] text-mute">{clp(l.price_original)} → {clp(l.price.amount)}</div></div>
              <span className="num rounded-md bg-good/10 px-2 py-0.5 text-[13px] font-semibold text-good">{pct(((l.price.amount - l.price_original) / l.price_original) * 100)}</span>
            </Link>
          ))}
        </section>
        <section className="card">
          <h2 className="mb-2 text-[19px] font-semibold">Qué modelos retienen mejor su valor</h2>
          <HBars rows={dep.items.map((d) => [`${d.model}`, Math.round(100 * (1 - d.annual_rate) ** 5)])} color="rgb(var(--good))" />
          <p className="mt-2 text-[13px] text-mute">% del valor que conserva tras 5 años, según la tasa ajustada a los datos actuales.</p>
        </section>
        <section className="card">
          <h2 className="mb-2 text-[19px] font-semibold">Marcas más publicadas</h2>
          <HBars rows={ov.brands.map((b) => [b.name, b.n])} />
          <h2 className="mb-2 mt-5 text-[19px] font-semibold">Actividad por región</h2>
          <HBars rows={ov.regions.slice(0, 7).map((r) => [r.name.replace(" de Santiago", ""), r.n])} />
        </section>
      </div>
    </>
  );
}
