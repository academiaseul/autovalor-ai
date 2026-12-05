// Deterministic Spanish summary built ONLY from engine outputs (no LLM, no invented facts).
// The LLM version (Phase 1b) must produce the same numbers; this template is its fallback.
import type { ListingDetail } from "./api";
import { clp, SIGNAL } from "./format";

export function summary(l: ListingDetail): string[] {
  const v = l.valuation, o = l.opportunity;
  if (!v || !o) return ["No hay suficientes autos comparables para estimar un valor confiable. Preferimos no entregar una cifra."];
  const d = v.deviation_pct ?? 0, a = Math.abs(d).toLocaleString("es-CL", { maximumFractionDigits: 1 });
  const pos = d <= -3 ? `está publicado ${a} % bajo el valor de mercado estimado` : d >= 3 ? `está publicado ${a} % sobre el valor de mercado estimado` : "está publicado en línea con el valor de mercado estimado";
  const owners = l.owners == null ? "No hay información del número de dueños; pide el certificado de anotaciones vigentes antes de avanzar."
    : l.owners_provenance === "verified" ? `El historial verificado indica ${l.owners} ${l.owners === 1 ? "dueño" : "dueños"}.`
    : `El vendedor declara ${l.owners} ${l.owners === 1 ? "dueño" : "dueños"}, dato aún no verificado.`;
  const risk = o.signals.length
    ? `Atención: ${o.signals.map((s) => (SIGNAL[s] ?? s).toLowerCase()).join("; ")}. Un precio muy bajo no es por sí solo una buena oportunidad: no transfieras dinero antes de ver el auto y verificar sus documentos.`
    : "No se detectaron señales de fraude en los datos disponibles.";
  const out = [`Este ${l.make} ${l.model} ${l.model_year} ${pos} (${clp(v.estimate.amount)}), calculado con ${v.comparables} avisos comparables y una confianza de ${v.confidence}/100. ${owners}`, risk];
  if (o.negotiation && o.negotiation[0] >= o.negotiation[1]) out.push(`El precio publicado (${clp(o.negotiation[0])}) ya está bajo el rango estimado: no hay margen de negociación que sugerir. Verifica primero por qué es tan bajo.`);
  else if (o.negotiation) out.push(`Oferta sugerida: entre ${clp(o.negotiation[0])} y ${clp(o.negotiation[1])}. Abre cerca del primer valor y no superes el segundo sin una inspección mecánica favorable.`);
  return out;
}
