import Link from "next/link";
import { api, type OppPoint } from "@/lib/api";
import { clp, km, mm } from "@/lib/format";
import { OpportunityScatter } from "@/components/charts";

export const dynamic = "force-dynamic";
export const metadata = { title: "Mejores oportunidades: precio de compra y de venta · AutoValor" };

const buy = (d: OppPoint["deal"]) => (d.buy_high - d.buy_low < 50_000 ? `hasta ${clp(d.buy_high)}` : `${clp(d.buy_low)} – ${clp(d.buy_high)}`);

export default async function Oportunidades({ searchParams }: { searchParams: Promise<{ modelo?: string }> }) {
  const sp = await searchParams;
  const models = (await api.models()).items;
  const model = models.find((m) => String(m.id) === sp.modelo);
  const map = await api.opportunityMap(model?.id, 12);
  const top = map.top;
  const below = map.points.filter((p) => p.price < p.estimate).length;
  return (
    <>
      <p className="-mx-[max(3vw,16px)] -mt-5 mb-5 bg-warn/10 px-[max(3vw,16px)] py-1.5 text-center text-[13px] text-warn">Datos sintéticos de demostración: precios, avisos y márgenes son ficticios.</p>
      <h1 className="text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">Mejores oportunidades: a cuánto comprar y a cuánto vender</h1>
      <p className="mt-1.5 max-w-[75ch] text-mute">
        Cada punto es un auto en venta: su precio publicado frente al valor de mercado estimado con autos comparables.
        Los que quedan bajo la línea están más baratos que el mercado. Solo rankeamos autos con buena confianza de valoración,
        sin señales de riesgo y sin precios «demasiado buenos para ser verdad» (más de 30 % bajo mercado).
      </p>
      <div className="my-4 flex flex-wrap gap-1.5" role="group" aria-label="Modelo">
        {[{ id: 0, model: "Todos" }, ...models].map((m) => {
          const on = (model?.id ?? 0) === m.id;
          return <Link key={m.id} href={m.id ? `/oportunidades?modelo=${m.id}` : "/oportunidades"} scroll={false} aria-current={on ? "true" : undefined}
            className={`min-h-[34px] rounded-full border px-3 py-1.5 text-[13px] no-underline ${on ? "border-ink bg-ink text-bg" : "border-line text-ink"}`}>{m.model}</Link>;
        })}
      </div>

      <section className="card">
        <h2 className="text-[19px] font-semibold">Precio publicado vs. valor de mercado{model ? `: ${model.make} ${model.model}` : ""}</h2>
        <p className="mb-2 text-[13px] text-mute">{map.points.length.toLocaleString("es-CL")} autos · {below.toLocaleString("es-CL")} publicados bajo su valor estimado · {top.length} cumplen todos los criterios. Toca un punto para ver el auto.</p>
        <OpportunityScatter points={map.points} ranked={top.map((t) => t.id)} />
      </section>

      <section className="card mt-4">
        <h2 className="text-[19px] font-semibold">Ranking: precio de compra y de venta</h2>
        <p className="mb-3 text-[13px] text-mute">
          <b className="text-ink">Comprar:</b> oferta sugerida (nunca sobre el precio publicado). <b className="text-ink">Vender:</b> publicar al valor de mercado estimado; «venta rápida» es el percentil 25 de los comparables.
          El margen supone que pagas el máximo de la oferta.
        </p>
        {top.length === 0 && <p className="text-mute">Ningún auto de este modelo cumple hoy todos los criterios.</p>}
        <div className="hidden overflow-x-auto md:block">
          <table className="w-full border-collapse text-sm">
            <thead><tr className="text-left text-[13px] text-mute">
              <th className="py-2 pr-2">#</th><th className="pr-3">Auto</th><th className="pr-3 text-right">Publicado</th>
              <th className="pr-3 text-right">Comprar</th><th className="pr-3 text-right">Vender (publicar a)</th><th className="pr-3 text-right">Venta rápida</th>
              <th className="pr-3 text-right">Margen bruto</th><th className="text-right">Puntaje</th></tr></thead>
            <tbody>{top.map((t, i) => (
              <tr key={t.id} className="border-t border-line">
                <td className="py-2.5 pr-2 font-bold">{i + 1}</td>
                <td className="pr-3"><Link href={`/auto/${t.id}`} className="font-semibold">{t.make} {t.model} {t.model_year}</Link>
                  <div className="text-[13px] text-mute">{km(t.mileage_km)} · {t.region} · confianza {t.confidence}/100</div></td>
                <td className="num pr-3 text-right">{clp(t.price)}</td>
                <td className="num pr-3 text-right font-semibold">{buy(t.deal)}</td>
                <td className="num pr-3 text-right font-semibold text-acc">{clp(t.deal.sell_asking)}</td>
                <td className="num pr-3 text-right">{clp(t.deal.sell_quick)}</td>
                <td className="num pr-3 text-right font-semibold text-good">+{mm(t.deal.gross_margin)} <span className="text-[13px] font-normal">({t.deal.gross_margin_pct.toLocaleString("es-CL")} %)</span></td>
                <td className="num text-right">{t.score}</td>
              </tr>))}</tbody>
          </table>
        </div>
        <div className="grid gap-2.5 md:hidden">{top.map((t, i) => (
          <Link key={t.id} href={`/auto/${t.id}`} className="rounded-xl border border-line p-3 text-ink no-underline">
            <div className="flex items-baseline justify-between gap-2"><b>{i + 1}. {t.make} {t.model} {t.model_year}</b><span className="num text-[13px] text-mute">puntaje {t.score}</span></div>
            <div className="text-[13px] text-mute">{km(t.mileage_km)} · {t.region} · publicado <span className="num">{clp(t.price)}</span></div>
            <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1.5 text-[13px]">
              <div className="col-span-2"><span className="text-mute">Comprar</span><b className="num block">{buy(t.deal)}</b></div>
              <div><span className="text-mute">Vender</span><b className="num block text-acc">{clp(t.deal.sell_asking)}</b></div>
              <div><span className="text-mute">Margen</span><b className="num block text-good">+{mm(t.deal.gross_margin)}</b></div>
            </div>
          </Link>))}
        </div>
        <p className="mt-3 text-[13px] text-mute">
          Estimaciones sobre precios de publicación, no precios de venta confirmados. El margen es bruto: antes de preparación, impuesto de transferencia, comisión y tiempo en venta.
          Verifica siempre papeles, prendas e inspección mecánica antes de pagar.
        </p>
      </section>
    </>
  );
}
