"use server";
import { API_URL } from "@/lib/api";
import { DEMO, demoValuation } from "@/lib/demo";

export type ValState = { ok: true; data: Record<string, any> } | { ok: false; error: string } | null;

export async function valueCar(_: ValState, form: FormData): Promise<ValState> {
  const num = (k: string) => { const v = String(form.get(k) ?? "").replace(/\./g, "").trim(); return v ? Number(v) : null; };
  const [make, model] = String(form.get("model") ?? "").split("|");
  const body = { make, model, model_year: num("year"), mileage_km: num("km"), version: form.get("version") || null, region: form.get("region") || null };
  if (!make || !body.model_year) return { ok: false, error: "Indica modelo y año." };
  if (DEMO) {
    const r = demoValuation(make, model, body.model_year, body.mileage_km);
    return "error" in r ? { ok: false, error: msg(r.error) } : { ok: true, data: r };
  }
  const res = await fetch(`${API_URL}/v1/valuations`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), cache: "no-store" });
  const json = await res.json().catch(() => null);
  if (res.ok) return { ok: true, data: json };
  return { ok: false, error: msg(json?.detail?.code) };
}

function msg(code: string | undefined) {
  return code === "insufficient_data" ? "No hay suficientes autos comparables para ese año. Preferimos no darte una cifra inventada."
    : code === "model_not_in_catalogue" ? "Ese modelo todavía no está cubierto." : "No pudimos calcular el valor. Revisa los datos e inténtalo de nuevo.";
}
