import type { Metadata } from "next";
import { api, type ListingDetail } from "@/lib/api";
import { CompareTable } from "@/components/CompareTable";

export const metadata: Metadata = { title: "Comparar vehículos" };
export const dynamic = "force-dynamic";

export default async function Comparar({ searchParams }: { searchParams: Promise<{ ids?: string }> }) {
  const ids = ((await searchParams).ids ?? "").split(",").filter((x) => /^[0-9a-f-]{36}$/i.test(x)).slice(0, 5);
  const [cars, dep] = await Promise.all([
    Promise.all(ids.map((id) => api.listing(id).catch(() => null))), api.depreciation(),
  ]);
  const curves = Object.fromEntries(dep.items.map((d) => [`${d.make} ${d.model}`, { annual_rate: d.annual_rate, km_rate_10k: d.km_rate_10k }]));
  return <CompareTable cars={cars.filter((c): c is ListingDetail => c !== null)} curves={curves} />;
}
