"use client";
import { useActionState, useState } from "react";
import type { ModelInfo } from "@/lib/api";
import { clp, km } from "@/lib/format";
import { valueCar, type ValState } from "./actions";

export function ValueForm({ models, initial, demo }: { models: ModelInfo[]; initial: { model?: string; year?: string }; demo?: boolean }) {
  const [state, action, pending] = useActionState<ValState, FormData>(valueCar, null);
  const [sel, setSel] = useState(initial.model ?? `${models[0].make}|${models[0].model}`);
  const versions = models.find((m) => `${m.make}|${m.model}` === sel)?.versions ?? [];
  const d = state?.ok ? state.data : null;
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[360px_minmax(0,1fr)]">
      <form action={action} className="grid gap-3 rounded-xl bg-panel p-4">
        <label className="label">Marca y modelo<select name="model" className="field" value={sel} onChange={(e) => setSel(e.target.value)}>
          {models.map((m) => <option key={m.id} value={`${m.make}|${m.model}`}>{m.make} {m.model}</option>)}</select></label>
        <label className="label">Versión (opcional)<select name="version" className="field" defaultValue=""><option value="">No sé / otra</option>{versions.map((v) => <option key={v.id} value={v.name}>{v.name}</option>)}</select></label>
        <div className="grid grid-cols-2 gap-2">
          <label className="label">Año<input name="year" type="number" min={2000} max={2026} required defaultValue={initial.year ?? "2019"} className="field" /></label>
          <label className="label">Kilometraje<input name="km" type="number" min={0} step={1000} placeholder="80000" className="field" /></label>
        </div>
        <label className="label">Región<select name="region" className="field" defaultValue="RM">
          {[["RM", "Metropolitana"], ["V", "Valparaíso"], ["VIII", "Biobío"], ["II", "Antofagasta"], ["IV", "Coquimbo"], ["X", "Los Lagos"], ["VII", "Maule"], ["IX", "Araucanía"], ["VI", "O'Higgins"]].map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></label>
        {demo && <p className="text-[13px] text-mute">Versión de demostración: el valor viene del mismo motor, calculado de antemano para la Región Metropolitana, sin versión y con el kilometraje redondeado a 10.000 km. La versión y la región elegidas no cambian el resultado.</p>}
        <button className="btn" disabled={pending}>{pending ? "Calculando…" : "Calcular valor"}</button>
      </form>
      <section aria-live="polite">
        {!state && <div className="rounded-xl border border-dashed border-line p-7 text-mute">Completa los datos para ver el valor de mercado de publicación, el rango y los autos con que se compara.</div>}
        {state && !state.ok && <div className="rounded-xl bg-warn/10 p-4 text-warn">{state.error}</div>}
        {d && (
          <div className="card">
            <div className="text-[13px] text-mute">Valor de mercado de publicación</div>
            <div className="num font-display text-[clamp(36px,5vw,56px)] font-bold leading-none text-acc">{clp(d.estimate.amount)}</div>
            <p className="mt-2">La mitad central de los comparables ajustados está entre <b className="num">{clp(d.p25.amount)}</b> y <b className="num">{clp(d.p75.amount)}</b>.</p>
            <p className="mt-1 text-[13px] text-mute">Base: {d.comparables} avisos comparables · confianza {d.confidence}/100{d.version_matched ? "" : " · sin versión exacta, la confianza baja"}. Una venta directa a automotora suele cerrarse bajo esta cifra.</p>
            <h2 className="mb-1 mt-4 text-[17px] font-semibold">Comparables con más peso</h2>
            <div className="overflow-x-auto"><table className="w-full border-collapse text-sm"><thead><tr><th>Año</th><th className="text-right">Km</th><th className="text-right">Publicado</th><th className="text-right">Ajustado a tu auto</th></tr></thead>
              <tbody>{d.top_comparables.map((c: any) => <tr key={c.id}><td>{c.model_year}</td><td className="num text-right">{km(c.mileage_km)}</td><td className="num text-right">{clp(c.price)}</td><td className="num text-right font-semibold">{clp(c.adjusted)}</td></tr>)}</tbody></table></div>
          </div>
        )}
      </section>
    </div>
  );
}
