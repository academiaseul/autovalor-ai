"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import type { ListingDetail } from "@/lib/api";
import { clp, km, pct } from "@/lib/format";
import { setCompare, useCompare } from "./compare";

// Approximate mixed consumption (L/100 km) by fuel and engine size. Demo assumption, editable by the user via km and fuel prices.
const consumption = (l: ListingDetail) => {
  if (l.fuel === "hybrid") return 5.0;
  const cc = l.engine_cc ?? 2000;
  return l.fuel === "diesel" ? 7.5 + (cc - 2400) / 1000 : 5.3 + (cc - 1200) / 350;
};

export function CompareTable({ cars, curves }: { cars: ListingDetail[]; curves: Record<string, { annual_rate: number; km_rate_10k: number }> }) {
  const router = useRouter();
  const [a, setA] = useState({ kmy: 15000, gas: 1290, dsl: 1010 });
  const ids = useCompare();
  useEffect(() => { if (!cars.length && ids.length) router.replace(`/comparar?ids=${ids.join(",")}`); }, [cars.length, ids, router]);
  if (!cars.length) return <div className="rounded-xl border border-dashed border-line p-7 text-center text-mute">Aún no hay autos en la comparación. Agrégalos desde la <Link href="/buscar">búsqueda</Link> o la ficha de cada vehículo.</div>;
  const calc = cars.map((l) => {
    const c = curves[`${l.make} ${l.model}`] ?? { annual_rate: 0.085, km_rate_10k: 0.012 };
    const f = (1 - c.annual_rate) * Math.exp((-c.km_rate_10k * a.kmy) / 1e4);
    const est = l.valuation?.estimate.amount ?? l.price.amount, r3 = est * f ** 3;
    const fuel = (consumption(l) / 100) * a.kmy * (l.fuel === "diesel" ? a.dsl : a.gas);
    const depY = (l.price.amount - r3) / 3;
    return { r3, fuel, depY, tco: fuel + depY };
  });
  type Row = [string, (number | null)[], (v: number) => string, boolean | null];
  const rows: Row[] = [
    ["Precio publicado", cars.map((l) => l.price.amount), clp, true],
    ["Valor estimado", cars.map((l) => l.valuation?.estimate.amount ?? null), clp, null],
    ["Desviación vs. mercado", cars.map((l) => l.valuation?.deviation_pct ?? null), (v) => pct(v), true],
    ["Puntaje de oportunidad", cars.map((l) => l.opportunity?.score ?? null), (v) => `${v}/100`, false],
    ["Año", cars.map((l) => l.model_year), String, false],
    ["Kilometraje", cars.map((l) => l.mileage_km), km, true],
    ["Dueños", cars.map((l) => l.owners), String, true],
    ["Valor de reventa estimado en 3 años", calc.map((c) => c.r3), clp, false],
    ["Depreciación anual estimada", calc.map((c) => c.depY), clp, true],
    ["Combustible anual (supuesto)", calc.map((c) => c.fuel), clp, true],
    ["Costo anual: depreciación + combustible", calc.map((c) => c.tco), clp, true],
    ["Confianza de la valoración", cars.map((l) => l.valuation?.confidence ?? null), (v) => `${v}/100`, false],
    ["Riesgo de fraude", cars.map((l) => l.opportunity?.fraud_risk ?? null), (v) => `${v}/100`, true],
  ];
  const win = calc.reduce((b, c, i) => (c.tco < calc[b].tco ? i : b), 0);
  const remove = (id: string) => { const next = ids.filter((x) => x !== id); setCompare(next); router.replace(next.length ? `/comparar?ids=${next.join(",")}` : "/comparar"); };
  return (
    <>
      <h1 className="mb-1.5 text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">{cars.length > 1 ? `${cars[win].make} ${cars[win].model} ${cars[win].model_year} tiene el menor costo anual estimado` : "Comparación"}</h1>
      <p className="mb-4 max-w-[70ch] text-mute">Costo anual = depreciación esperada en 3 años (tasa ajustada de cada modelo) + combustible con los supuestos de abajo. No incluye seguro, mantención ni permiso de circulación.</p>
      <section className="card overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead><tr><th />{cars.map((l) => (
            <th key={l.id} className="min-w-[9.5em] text-right align-top"><Link href={`/auto/${l.id}`} className="font-semibold text-ink">{l.make} {l.model} {l.model_year}</Link><br /><span className="text-xs">{l.version}</span><br />
              <button className="btn-o mt-1.5 min-h-[34px] px-2.5 text-[13px]" onClick={() => remove(l.id)}>Quitar</button></th>))}</tr></thead>
          <tbody>{rows.map(([lab, vals, f, low]) => {
            const nums = vals.filter((x): x is number => x != null);
            const best = low === null || nums.length < 2 ? null : low ? Math.min(...nums) : Math.max(...nums);
            return <tr key={lab}><td>{lab}</td>{vals.map((v, i) => <td key={i} className={`num text-right ${v === best ? "font-semibold text-good" : ""}`}>{v == null ? <span className="text-mute">No disponible</span> : f(v)}</td>)}</tr>;
          })}</tbody>
        </table>
        <p className="mt-2 text-[13px] text-mute">En verde, el mejor valor de cada fila. Consumo mixto aproximado según combustible y cilindrada.</p>
      </section>
      <section className="mt-4 rounded-xl bg-panel p-4">
        <h2 className="mb-2 text-[19px] font-semibold">Supuestos</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          {([["kmy", "Km por año", 1000], ["gas", "Bencina 93 (CLP/litro)", 10], ["dsl", "Diésel (CLP/litro)", 10]] as const).map(([k, t, step]) => (
            <label key={k} className="label">{t}<input type="number" className="field" step={step} min={0} value={a[k]} onChange={(e) => setA({ ...a, [k]: Number(e.target.value) || 0 })} /></label>))}
        </div>
      </section>
    </>
  );
}
