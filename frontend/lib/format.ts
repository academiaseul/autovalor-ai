// es-CL formatting: $13.950.000 · 133.000 km · 4,4 %
export const clp = (n: number | null | undefined) => (n == null ? "—" : "$" + Math.round(n).toLocaleString("es-CL"));
export const mm = (n: number | null | undefined) =>
  n == null ? "—" : "$" + (n / 1e6).toLocaleString("es-CL", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " M";
export const km = (n: number | null | undefined) => (n == null ? "—" : Math.round(n).toLocaleString("es-CL") + " km");
export const pct = (n: number, d = 1) =>
  (n > 0 ? "+" : "") + n.toLocaleString("es-CL", { minimumFractionDigits: d, maximumFractionDigits: d }) + " %";
export const FUEL: Record<string, string> = { gasoline: "Bencina", diesel: "Diésel", hybrid: "Híbrido", phev: "Híbrido enchufable", electric: "Eléctrico", lpg: "Gas", cng: "GNC" };
export const TRANS: Record<string, string> = { manual: "Manual", automatic: "Automática", cvt: "CVT", dct: "Doble embrague", amt: "Secuencial" };
export const PROV: Record<string, string> = { verified: "Verificado", seller_declared: "Declarado por vendedor", inferred: "Inferido", unavailable: "No disponible" };
export const SIGNAL: Record<string, string> = {
  precio_anormalmente_bajo: "Precio anormalmente bajo frente a comparables (más de 30 % bajo el valor estimado)",
  precio_muy_bajo: "Precio muy bajo frente a comparables",
  fotos_duplicadas_otro_vendedor: "Fotos usadas también por otro vendedor",
  especificaciones_inconsistentes: "Kilometraje o año inconsistentes",
  texto_de_riesgo: "El aviso pide depósito previo o indica vendedor fuera del país",
  pocas_fotos: "Menos de 3 fotografías",
  cuenta_vendedor_nueva: "Cuenta del vendedor con menos de 7 días",
};
export const BAND_COLOR: Record<string, string> = {
  exceptional: "rgb(var(--good))", attractive: "rgb(var(--good))", fair: "rgb(var(--acc))",
  expensive: "rgb(var(--warn))", poor: "rgb(var(--bad))", risk_review: "rgb(var(--bad))", insufficient_data: "rgb(var(--q))",
};
