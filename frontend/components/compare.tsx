"use client";
import Link from "next/link";
import { useSyncExternalStore } from "react";

const KEY = "av-compare";
const listeners = new Set<() => void>();
const read = (): string => { try { return localStorage.getItem(KEY) ?? "[]"; } catch { return "[]"; } };
const subscribe = (f: () => void) => { listeners.add(f); window.addEventListener("storage", f); return () => { listeners.delete(f); window.removeEventListener("storage", f); }; };
export function useCompare(): string[] {
  const raw = useSyncExternalStore(subscribe, read, () => "[]");
  try { return JSON.parse(raw); } catch { return []; }
}
export function setCompare(ids: string[]) {
  try { localStorage.setItem(KEY, JSON.stringify(ids.slice(0, 5))); } catch {}
  listeners.forEach((f) => f());
}

export function CompareButton({ id, full }: { id: string; full?: boolean }) {
  const ids = useCompare();
  const on = ids.includes(id);
  const toggle = () => {
    if (on) setCompare(ids.filter((x) => x !== id));
    else if (ids.length < 5) setCompare([...ids, id]);
  };
  const disabled = !on && ids.length >= 5;
  return (
    <button type="button" onClick={toggle} aria-pressed={on} disabled={disabled}
      className={full ? "btn" : "btn-o min-h-[34px] px-2.5 text-[13px]"} title={disabled ? "Máximo 5 vehículos" : undefined}>
      {on ? (full ? "Quitar de comparación" : "En comparación") : full ? "Agregar a comparación" : "Comparar"}
    </button>
  );
}

export function CompareBar() {
  const ids = useCompare();
  if (!ids.length) return null;
  return (
    <div className="sticky bottom-3 z-10 mt-4 flex flex-wrap items-center justify-between gap-2.5 rounded-xl bg-ink px-3.5 py-2.5 text-bg">
      <span>{ids.length} de 5 vehículos para comparar</span>
      <Link href={`/comparar?ids=${ids.join(",")}`} className="inline-flex min-h-[34px] items-center rounded-lg bg-bg px-3 text-[13px] font-semibold text-ink">Comparar ahora</Link>
    </div>
  );
}
