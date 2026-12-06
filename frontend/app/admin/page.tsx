import type { Metadata } from "next";
import { api, ApiError } from "@/lib/api";

export const metadata: Metadata = { title: "Calidad de datos", robots: { index: false } };
export const dynamic = "force-dynamic";
// Staff only. In this phase the page relies on the server-side AV_ADMIN_TOKEN; staff login (Supabase roles) replaces it.

type Src = { code: string; name: string; access: string; legal: string; enabled: boolean; is_synthetic: boolean; active_listings: number; last_run: null | { started_at: string; status: string; fetched: number; new_listings: number; updated: number; rejected: number } };
type Dq = { code: string; check_code: string; value: number; threshold: number; passed: boolean };
const CHECK: Record<string, string> = { price_out_of_range_rate: "Precios fuera de rango (%)", rejection_rate: "Registros rechazados (%)", version_match_rate: "Versión reconocida (%)", owners_coverage: "Avisos con dato de dueños (%)", stale_listing_rate: "Avisos sin actualizar en 48 h (%)" };

export default async function Admin() {
  if (!process.env.AV_ADMIN_TOKEN) return <p className="text-mute">Panel no configurado (falta AV_ADMIN_TOKEN en el servidor).</p>;
  const data = await Promise.all([
    api.admin<{ items: Src[] }>("/sources"), api.admin<{ items: Dq[] }>("/dq-checks"),
    api.admin<{ clusters: number; clustered_listings: number; open_reviews: number }>("/dedup"),
    api.admin<{ valued: number; mean_confidence: number; low_confidence: number; risk_review: number }>("/valuation-health"),
  ]).catch((e) => { if (e instanceof ApiError && e.status === 403) return null; throw e; });
  if (!data) return <p className="text-mute">La API rechazó el token de administración: AV_ADMIN_TOKEN debe ser el mismo en la web y en la API.</p>;
  const [src, dq, dd, vh] = data;
  const failing = dq.items.filter((d) => !d.passed);
  return (
    <>
      <h1 className="text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">{failing.length ? `Calidad de datos: ${failing.length} ${failing.length === 1 ? "alerta abierta" : "alertas abiertas"}` : "Calidad de datos: todos los controles en verde"}</h1>
      <p className="mb-4 mt-1.5 text-mute">Conectores, deduplicación, validaciones y salud del motor de valoración.</p>
      <section className="card overflow-x-auto">
        <h2 className="mb-2 text-[19px] font-semibold">Conectores</h2>
        <table className="w-full border-collapse text-sm"><thead><tr><th>Fuente</th><th>Acceso</th><th>Estado legal</th><th>Activo</th><th>Última corrida</th><th className="text-right">Avisos activos</th><th className="text-right">Leídos</th><th className="text-right">Nuevos</th><th className="text-right">Rechazados</th></tr></thead>
          <tbody>{src.items.map((s) => (
            <tr key={s.code}><td><b>{s.name}</b>{s.is_synthetic && <span className="ml-1.5 text-xs text-warn">sintética</span>}</td><td>{s.access}</td>
              <td><span className={`rounded-md px-2 py-0.5 text-[13px] font-semibold ${s.legal === "approved" ? "bg-good/10 text-good" : "bg-warn/10 text-warn"}`}>{s.legal === "approved" ? "Aprobada" : "En revisión"}</span></td>
              <td>{s.enabled ? "Sí" : "No"}</td><td className="whitespace-nowrap">{s.last_run ? new Date(s.last_run.started_at).toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" }) + " · " + s.last_run.status : "—"}</td>
              <td className="num text-right">{s.active_listings}</td><td className="num text-right">{s.last_run?.fetched ?? "—"}</td><td className="num text-right">{s.last_run?.new_listings ?? "—"}</td><td className="num text-right">{s.last_run?.rejected ?? "—"}</td></tr>))}</tbody></table>
      </section>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <section className="card">
          <h2 className="mb-2 text-[19px] font-semibold">Validaciones automáticas</h2>
          {dq.items.map((d) => (<div key={d.code + d.check_code} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-line py-2 last:border-0">
            <div><b>{CHECK[d.check_code] ?? d.check_code}</b><div className="text-[13px] text-mute">{d.code} · umbral {d.threshold}</div></div>
            <span className={`num rounded-md px-2 py-0.5 text-[13px] font-semibold ${d.passed ? "bg-good/10 text-good" : "bg-bad/10 text-bad"}`}>{d.value.toLocaleString("es-CL", { maximumFractionDigits: 1 })}</span></div>))}
        </section>
        <section className="card">
          <h2 className="mb-2 text-[19px] font-semibold">Deduplicación y motor</h2>
          <dl className="grid">{[["Grupos de avisos duplicados", dd.clusters], ["Avisos agrupados", dd.clustered_listings], ["Pares en revisión manual", dd.open_reviews],
            ["Autos valorados", vh.valued], ["Confianza media", Math.round(vh.mean_confidence) + "/100"], ["Con confianza < 40", vh.low_confidence], ["En revisión por riesgo", vh.risk_review]].map(([k, v]) => (
            <div key={String(k)} className="flex justify-between border-b border-line py-2 text-sm last:border-0"><dt className="text-mute">{k}</dt><dd className="num m-0 font-semibold">{v}</dd></div>))}</dl>
        </section>
      </div>
    </>
  );
}
