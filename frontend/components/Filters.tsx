"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, useTransition } from "react";
import type { ModelInfo } from "@/lib/api";
import { FUEL, TRANS } from "@/lib/format";

const REGIONS: [string, string][] = [["RM", "Metropolitana"], ["V", "Valparaíso"], ["VIII", "Biobío"], ["II", "Antofagasta"], ["IV", "Coquimbo"], ["X", "Los Lagos"], ["VII", "Maule"], ["IX", "Araucanía"], ["VI", "O'Higgins"]];
const YEARS = Array.from({ length: 12 }, (_, i) => 2015 + i);

export function Filters({ models }: { models: ModelInfo[] }) {
  const router = useRouter(), path = usePathname(), sp = useSearchParams();
  const [open, setOpen] = useState(false);
  const [pending, start] = useTransition();
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const [score, setScore] = useState(sp.get("score_min") ?? "0");
  useEffect(() => setScore(sp.get("score_min") ?? "0"), [sp]);

  const update = (form: HTMLFormElement) => {
    const p = new URLSearchParams();
    new FormData(form).forEach((v, k) => { if (v !== "" && !(k === "score_min" && v === "0")) p.set(k, String(v)); });
    if (sp.get("sort")) p.set("sort", sp.get("sort")!);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => start(() => router.replace(`${path}?${p}`, { scroll: false })), 250);
  };
  const sel = (name: string, label: string, opts: [string, string][], all: string) => (
    <label className="label">{label}
      <select name={name} defaultValue={sp.get(name) ?? ""} className="field">
        <option value="">{all}</option>{opts.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
      </select>
    </label>
  );
  return (
    <div>
      <button type="button" className="btn-o mb-2.5 w-full lg:hidden" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Ocultar filtros" : "Filtros"}</button>
      <form key={sp.toString()} onChange={(e) => update(e.currentTarget)} onSubmit={(e) => e.preventDefault()} autoComplete="off"
        className={`${open ? "grid" : "hidden"} gap-3 rounded-xl bg-panel p-4 lg:sticky lg:top-[76px] lg:grid`} aria-busy={pending}>
        {sel("model_id", "Marca y modelo", models.map((m) => [String(m.id), `${m.make} ${m.model}`]), "Todos")}
        <div className="grid grid-cols-2 gap-2">
          {sel("year_min", "Año desde", YEARS.map((y) => [String(y), String(y)]), "Cualquiera")}
          {sel("year_max", "Año hasta", YEARS.map((y) => [String(y), String(y)]), "Cualquiera")}
        </div>
        <label className="label">Presupuesto máximo (CLP)<input name="price_max" type="number" inputMode="numeric" step={500000} min={0} placeholder="Sin límite" defaultValue={sp.get("price_max") ?? ""} className="field" /></label>
        <label className="label">Kilometraje máximo<input name="km_max" type="number" inputMode="numeric" step={5000} min={0} placeholder="Sin límite" defaultValue={sp.get("km_max") ?? ""} className="field" /></label>
        <div className="grid grid-cols-2 gap-2">
          {sel("owners_max", "Dueños máx.", [["1", "1"], ["2", "2"], ["3", "3"]], "Cualquiera")}
          {sel("seller_kind", "Vendedor", [["private", "Particular"], ["dealer", "Automotora"]], "Todos")}
        </div>
        <div className="grid grid-cols-2 gap-2">
          {sel("fuel", "Combustible", Object.entries(FUEL).slice(0, 4), "Todos")}
          {sel("transmission", "Transmisión", Object.entries(TRANS).slice(0, 4), "Todas")}
        </div>
        {sel("region", "Región", REGIONS, "Todo Chile")}
        <label className="label">Puntaje de oportunidad mínimo: <b className="text-ink">{score}</b>
          <input name="score_min" type="range" min={0} max={90} step={5} value={score} onChange={(e) => setScore(e.target.value)} className="accent-[rgb(var(--acc))]" />
        </label>
        <button type="button" className="btn-o" onClick={() => router.replace(path, { scroll: false })}>Limpiar filtros</button>
      </form>
    </div>
  );
}

export function SortSelect({ value }: { value: string }) {
  const router = useRouter(), path = usePathname(), sp = useSearchParams();
  return (
    <label className="flex items-center gap-2 text-[13px] text-mute">Ordenar
      <select className="field w-auto" value={value} onChange={(e) => { const p = new URLSearchParams(sp); p.set("sort", e.target.value); p.delete("offset"); router.replace(`${path}?${p}`, { scroll: false }); }}>
        <option value="score">Mejor puntaje</option><option value="deviation">Mayor descuento vs. mercado</option>
        <option value="price">Menor precio</option><option value="km">Menor kilometraje</option><option value="newest">Más recientes</option>
      </select>
    </label>
  );
}
