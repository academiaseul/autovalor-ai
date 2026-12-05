import Link from "next/link";
import { Suspense } from "react";
import type { Metadata } from "next";
import { api } from "@/lib/api";
import { Filters, SortSelect } from "@/components/Filters";
import { ListingCard } from "@/components/ListingCard";
import { CompareBar } from "@/components/compare";

export const metadata: Metadata = { title: "Buscar autos usados" };
export const dynamic = "force-dynamic";
const KEYS = ["model_id", "year_min", "year_max", "price_max", "km_max", "owners_max", "fuel", "transmission", "region", "seller_kind", "score_min", "sort", "q"];
const LIMIT = 20;

export default async function Buscar({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams;
  const params: Record<string, string | number> = { limit: LIMIT, offset: Number(sp.offset ?? 0) || 0 };
  KEYS.forEach((k) => { if (sp[k]) params[k] = sp[k]; });
  const [page, models] = await Promise.all([api.listings(params), api.models()]);
  const link = (offset: number) => { const p = new URLSearchParams(Object.entries(sp).filter(([k]) => k !== "offset")); if (offset) p.set("offset", String(offset)); return `/buscar?${p}`; };
  const off = Number(params.offset);
  return (
    <>
      <div className="mb-4">
        <h1 className="text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">Búsqueda inteligente</h1>
        <p className="mt-1.5 max-w-[70ch] text-mute">Cada resultado muestra precio publicado, valor de mercado estimado y desviación. Los autos publicados en varias fuentes aparecen una sola vez.</p>
      </div>
      <div className="grid items-start gap-5 lg:grid-cols-[280px_minmax(0,1fr)]">
        <Suspense><Filters models={models.items} /></Suspense>
        <section>
          <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2.5">
            <b>{page.total.toLocaleString("es-CL")} {page.total === 1 ? "auto" : "autos"}{page.total > LIMIT ? ` · ${off + 1}–${Math.min(off + LIMIT, page.total)}` : ""}</b>
            <Suspense><SortSelect value={sp.sort ?? "score"} /></Suspense>
          </div>
          <div className="grid gap-2.5">
            {page.items.length ? page.items.map((l) => <ListingCard key={l.id} l={l} />)
              : <div className="rounded-xl border border-dashed border-line p-7 text-center text-mute">Ningún auto cumple estos filtros. Prueba ampliar el presupuesto o el rango de años.</div>}
          </div>
          {page.total > LIMIT && (
            <nav className="mt-4 flex justify-between gap-2" aria-label="Páginas">
              {off > 0 ? <Link className="btn-o" href={link(Math.max(0, off - LIMIT))}>Anteriores</Link> : <span />}
              {page.next_offset != null && <Link className="btn-o" href={link(page.next_offset)}>Siguientes</Link>}
            </nav>
          )}
          <CompareBar />
        </section>
      </div>
    </>
  );
}
