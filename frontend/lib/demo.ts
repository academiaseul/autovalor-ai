// Demo mode: answers the API's read endpoints from demo/snapshot.json, a snapshot of the
// real API over the SYNTHETIC demo market (backend/scripts/export_demo_snapshot.py).
// Used when the app runs with no backend, e.g. on Vercel without AV_API_URL.
import { readFileSync } from "node:fs";
import path from "node:path";
import type { ListingDetail, ModelInfo } from "./api";

export const DEMO = process.env.AV_DEMO === "1" || (process.env.VERCEL === "1" && !process.env.AV_API_URL);

type Snap = {
  search_order: string[]; details: Record<string, ListingDetail>; history: Record<string, unknown>;
  comparables: Record<string, unknown[]>; overview: unknown; opportunities: unknown; price_cuts: unknown;
  segments: Record<string, unknown>; depreciation: unknown; opportunity_map: Record<string, unknown>; models: { items: ModelInfo[] };
  admin: Record<string, unknown>; valuation_grid: Record<string, Record<string, any>>;
};
let snap: Snap | null = null;
const S = () => (snap ??= JSON.parse(readFileSync(path.join(process.cwd(), "demo", "snapshot.json"), "utf8")) as Snap);

export class DemoNotFound extends Error {}

const num = (v: string | null) => (v === null || v === "" ? null : Number(v));
const SORT: Record<string, (a: ListingDetail, b: ListingDetail) => number> = {
  score: (a, b) => (b.opportunity?.score ?? -1) - (a.opportunity?.score ?? -1),
  deviation: (a, b) => (a.valuation?.deviation_pct ?? 1e9) - (b.valuation?.deviation_pct ?? 1e9),
  price: (a, b) => a.price.amount - b.price.amount,
  km: (a, b) => (a.mileage_km ?? 1e12) - (b.mileage_km ?? 1e12),
  newest: (a, b) => b.first_seen_at.localeCompare(a.first_seen_at),
};

function search(q: URLSearchParams) {
  const s = S();
  const modelKey = new Map(s.models.items.map((m) => [m.id, `${m.make}|${m.model}`.toLowerCase()]));
  const mid = num(q.get("model_id"));
  const text = (q.get("q") ?? "").toLowerCase().trim();
  const f: [string, (l: ListingDetail, v: string) => boolean][] = [
    ["make", (l, v) => l.make.toLowerCase() === v.toLowerCase()],
    ["model", (l, v) => l.model.toLowerCase() === v.toLowerCase()],
    ["year_min", (l, v) => l.model_year >= +v], ["year_max", (l, v) => l.model_year <= +v],
    ["price_max", (l, v) => l.price.amount <= +v], ["km_max", (l, v) => l.mileage_km !== null && l.mileage_km <= +v],
    ["owners_max", (l, v) => l.owners !== null && l.owners <= +v], ["fuel", (l, v) => l.fuel === v],
    ["transmission", (l, v) => l.transmission === v], ["region", (l, v) => l.region === v],
    ["seller_kind", (l, v) => l.seller_kind === v],
    ["score_min", (l, v) => (l.opportunity?.score ?? -1) >= +v],
    ["deviation_max", (l, v) => (l.valuation?.deviation_pct ?? Infinity) <= +v],
  ];
  let rows = s.search_order.map((id) => s.details[id]).filter((l) =>
    (mid === null || `${l.make}|${l.model}`.toLowerCase() === modelKey.get(mid)) &&
    (!text || `${l.make} ${l.model} ${l.version ?? ""} ${l.commune ?? ""} ${l.color ?? ""}`.toLowerCase().includes(text)) &&
    f.every(([k, ok]) => !q.get(k) || ok(l, q.get(k)!)));
  rows = [...rows].sort((a, b) => SORT[q.get("sort") ?? "score"]?.(a, b) || a.id.localeCompare(b.id));
  const off = num(q.get("offset")) ?? 0, lim = Math.min(num(q.get("limit")) ?? 20, 50);
  return { total: rows.length, items: rows.slice(off, off + lim), next_offset: off + lim < rows.length ? off + lim : null };
}

/** Same paths and shapes as the API's /v1 read endpoints. */
export function demoGet(pathWithQuery: string): unknown {
  const s = S();
  const [p, qs] = pathWithQuery.split("?");
  const q = new URLSearchParams(qs);
  const parts = p.split("/").filter(Boolean).map(decodeURIComponent);
  const need = <T,>(x: T | undefined) => { if (x === undefined) throw new DemoNotFound(p); return x; };
  if (p === "/listings") return search(q);
  if (parts[0] === "listings" && parts.length === 2) return need(s.details[parts[1]]);
  if (parts[0] === "listings" && parts[2] === "price-history") return need(s.history[parts[1]]);
  if (parts[0] === "listings" && parts[2] === "comparables") return { items: need(s.comparables[parts[1]]) };
  if (p === "/market/overview") return s.overview;
  if (p === "/market/opportunities") return s.opportunities;
  if (p === "/market/price-cuts") return s.price_cuts;
  if (p === "/market/segments") return need(s.segments[q.get("model_id") ?? ""]);
  if (p === "/market/depreciation") return s.depreciation;
  if (p === "/market/opportunity-map") {
    const m = need(s.opportunity_map[q.get("model_id") || "all"]) as { top: unknown[] };
    return { ...m, top: m.top.slice(0, Math.min(num(q.get("limit")) ?? 12, 50)) };
  }
  if (p === "/catalogue/models") return s.models;
  if (parts[0] === "admin") return need(s.admin["/" + parts.slice(1).join("/")]);
  throw new DemoNotFound(p);
}

/** «¿Cuánto vale mi auto?» in demo mode: the engine's own answer, pre-computed for
 *  Región Metropolitana, no version, mileage rounded to the nearest 10.000 km. */
export function demoValuation(make: string, model: string, year: number, km: number | null) {
  const s = S();
  const m = s.models.items.find((x) => x.make === make && x.model === model);
  if (!m) return { error: "model_not_in_catalogue" };
  const k = Math.min(250_000, Math.max(0, Math.round((km ?? 80_000) / 10_000) * 10_000));
  return s.valuation_grid[`${m.id}|${year}|${k}`] ?? { error: "insufficient_data" };
}
