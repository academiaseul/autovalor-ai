import type { Metadata } from "next";
import { api } from "@/lib/api";
import { ValueForm } from "./ValueForm";
import { DEMO } from "@/lib/demo";

export const metadata: Metadata = { title: "¿Cuánto vale mi auto?" };
export const dynamic = "force-dynamic";

export default async function Valorar({ searchParams }: { searchParams: Promise<{ make?: string; model?: string; year?: string }> }) {
  const sp = await searchParams;
  const models = (await api.models()).items;
  return (
    <>
      <h1 className="text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">¿Cuánto vale mi auto?</h1>
      <p className="mb-4 mt-1.5 max-w-[70ch] text-mute">Gratis y sin registro. Calculamos el valor con autos comparables publicados hoy, ajustados por año, kilometraje, versión y región.</p>
      <ValueForm demo={DEMO} models={models} initial={{ model: sp.make && sp.model ? `${sp.make}|${sp.model}` : undefined, year: sp.year }} />
    </>
  );
}
