import { DEMO, DemoNotFound, demoGet } from "./demo";
// Typed client for the AutoValor API (backend/app/api/v1). Server components call it directly.
export const API_URL = process.env.AV_API_URL ?? process.env.NEXT_PUBLIC_AV_API_URL ?? "http://localhost:8000";

export type Money = { amount: number; currency: string };
export type Provenance = "verified" | "seller_declared" | "inferred" | "unavailable";
export type Valuation = {
  basis: "asking_market" | "transaction_calibrated"; estimate: Money; p10: Money | null; p25: Money | null;
  p75: Money | null; p90: Money | null; confidence: number; comparables: number; deviation_pct: number | null;
  computed_at: string | null; model: string;
};
export type Opportunity = {
  score: number; band: string; label: string; fraud_risk: number; signals: string[];
  negotiation: [number, number] | null; components: Record<string, number> | null;
};
export type Listing = {
  id: string; make: string; model: string; version: string | null; model_year: number; price: Money;
  mileage_km: number | null; mileage_provenance: Provenance; owners: number | null; owners_provenance: Provenance;
  fuel: string | null; transmission: string | null; seller_kind: string; region: string | null; commune: string | null;
  days_on_market: number; sources: string[]; url: string | null; synthetic: boolean; body: string | null;
  valuation: Valuation | null; opportunity: Opportunity | null;
};
export type ListingDetail = Listing & {
  color: string | null; drivetrain: string | null; history_status: string; accident_reported: boolean | null;
  photo_count: number; price_original: Money | null; first_seen_at: string; engine_cc: number | null;
  trim_level: string | null; dealer_name: string | null; region_name: string | null;
};
export type Page = { total: number; items: Listing[]; next_offset: number | null };
export type Comparable = {
  id: string; model: string; model_year: number; version: string | null; mileage_km: number | null;
  raw_price: number; adjusted_price: number; weight: number; adjustments: Record<string, number>;
};
export type ModelInfo = { id: number; make: string; model: string; body: string; segment: string; versions: { id: number; name: string; trim: string }[] };
export type Segment = { model_year: number; n: number; p25: number; median: number; p75: number; median_km: number };

export class ApiError extends Error {
  constructor(public status: number, public body: unknown) { super(`API ${status}`); }
}

async function call<T>(path: string, init?: RequestInit & { revalidate?: number }): Promise<T> {
  if (DEMO) {
    try { return demoGet(path) as T; } catch (e) { if (e instanceof DemoNotFound) throw new ApiError(404, null); throw e; }
  }
  const res = await fetch(`${API_URL}/v1${path}`, {
    ...init,
    headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
    next: { revalidate: init?.revalidate ?? 60 },
  });
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null));
  return res.json() as Promise<T>;
}

const qs = (p: Record<string, string | number | undefined | null>) =>
  new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== "") as [string, string][]).toString();

export type Deal = { buy_low: number; buy_high: number; sell_asking: number; sell_quick: number; gross_margin: number; gross_margin_pct: number };
export type OppPoint = { id: string; make: string; model: string; version: string | null; model_year: number; mileage_km: number | null; region: string | null;
  price: number; estimate: number; p25: number; p75: number; confidence: number; deviation_pct: number; score: number | null; band: string | null;
  fraud_risk: number | null; dom: number; deal: Deal };
export type OppMap = { basis: string; note: string; points: { id: string; model: string; model_year: number; price: number; estimate: number; band: string | null; score: number | null }[]; top: OppPoint[] };

export const api = {
  listings: (p: Record<string, string | number | undefined>) => call<Page>(`/listings?${qs(p)}`),
  listing: (id: string) => call<ListingDetail>(`/listings/${encodeURIComponent(id)}`),
  priceHistory: (id: string) => call<{ prices: { observed_at: string; price: number }[]; status: { observed_at: string; status: string }[] }>(`/listings/${encodeURIComponent(id)}/price-history`),
  comparables: (id: string) => call<{ items: Comparable[] }>(`/listings/${encodeURIComponent(id)}/comparables`),
  overview: () => call<{ kpis: Record<string, number | boolean>; brands: { name: string; n: number }[]; regions: { name: string; n: number }[] }>(`/market/overview`),
  opportunities: (days = 30, limit = 6) => call<{ items: Listing[] }>(`/market/opportunities?${qs({ since_days: days, limit })}`),
  priceCuts: (limit = 6) => call<{ items: (Listing & { price_original: number })[] }>(`/market/price-cuts?limit=${limit}`),
  segments: (modelId: number) => call<{ years: Segment[]; depreciation: { annual_rate: number; km_rate_10k: number; n_obs: number } | null }>(`/market/segments?model_id=${modelId}`),
  depreciation: () => call<{ items: { model_id: number; make: string; model: string; annual_rate: number; km_rate_10k: number; n_obs: number }[] }>(`/market/depreciation`),
  opportunityMap: (modelId?: number, limit = 12) => call<OppMap>(`/market/opportunity-map?${qs({ model_id: modelId, limit })}`),
  models: () => call<{ items: ModelInfo[] }>(`/catalogue/models`, { revalidate: 3600 }),
  admin: <T,>(path: string) => call<T>(`/admin${path}`, { headers: { "X-Admin-Token": process.env.AV_ADMIN_TOKEN ?? "" }, revalidate: 0 }),
};
