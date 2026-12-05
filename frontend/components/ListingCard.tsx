import Link from "next/link";
import type { Listing } from "@/lib/api";
import { clp, km } from "@/lib/format";
import { CompareButton } from "./compare";
import { CarIcon, DeviationChip, Owners, ScoreDial } from "./ui";

export function ListingCard({ l }: { l: Listing }) {
  const href = `/auto/${l.id}`;
  return (
    <article className="grid grid-cols-[64px_minmax(0,1fr)] items-center gap-3.5 rounded-xl border border-line bg-bg p-3 hover:border-acc sm:grid-cols-[96px_minmax(0,1fr)_auto]">
      <Link href={href} className="grid aspect-[4/3] place-items-center rounded-lg bg-panel" aria-label="Ver análisis"><CarIcon body={l.body} /></Link>
      <div>
        <Link href={href} className="text-ink no-underline"><b>{l.make} {l.model} {l.model_year}</b> <span className="text-[13px] text-mute">{l.version}</span></Link>
        <div className="mt-1.5 flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <b className="num font-display text-[19px]">{clp(l.price.amount)}</b>
          {l.valuation && <span className="text-[13px] text-mute">Valor estimado <span className="num">{clp(l.valuation.estimate.amount)}</span></span>}
          <DeviationChip d={l.valuation?.deviation_pct} />
        </div>
        <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[13px] text-mute">
          <span className="num">{km(l.mileage_km)}</span>
          <Owners l={l} />
          <span>{[l.commune, l.region].filter(Boolean).join(", ")}</span>
          <span>{l.seller_kind === "dealer" ? "Automotora" : "Particular"}</span>
          <span>{l.sources.join(" · ")}{l.sources.length > 1 ? ` (1 auto, ${l.sources.length} avisos)` : ""}</span>
          {l.url ? <a href={l.url} rel="noopener noreferrer" target="_blank">Aviso original</a> : null}
        </div>
      </div>
      <div className="col-span-2 flex items-center justify-between gap-2 sm:col-span-1 sm:grid sm:justify-items-end">
        {l.opportunity && <div className="flex items-center gap-2 sm:grid sm:justify-items-end"><ScoreDial o={l.opportunity} /><span className="text-right text-[13px] font-semibold" style={{ maxWidth: "11em" }}>{l.opportunity.label}</span></div>}
        <CompareButton id={l.id} />
      </div>
    </article>
  );
}
