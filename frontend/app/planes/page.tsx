import type { Metadata } from "next";
export const metadata: Metadata = { title: "Planes" };

const P: [string, string, string, string[]][] = [
  ["Gratis", "$0", "Búsqueda y valoración básica", ["3 valoraciones al día", "1 alerta", "Comparar 2 autos"]],
  ["Informe individual", "$2.990", "Pago único por auto", ["Informe PDF completo", "Comparables y ajustes", "Rango de negociación", "Señales de riesgo"]],
  ["Comprador Pro", "$4.990/mes", "Mientras buscas auto", ["Valoraciones sin límite práctico", "10 alertas", "Comparar 5 autos", "5 informes al mes"]],
  ["Automotora Pro", "$49.990/mes", "Para automotoras", ["3 usuarios", "Hasta 150 autos", "Precio recomendado y competencia", "Exportación CSV y Excel"]],
  ["Enterprise", "Desde $199.990/mes", "Bancos, financieras, aseguradoras", ["API y SSO", "Valoración masiva de cartera", "SLA y soporte"]],
];

export default function Planes() {
  return (
    <>
      <h1 className="text-[clamp(26px,3.4vw,38px)] font-bold leading-tight">Planes</h1>
      <p className="mb-4 mt-1.5 max-w-[70ch] text-mute">Precios en CLP con IVA incluido. El pago se habilita en la siguiente fase (Flow o Mercado Pago).</p>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(14em,1fr))] gap-3">
        {P.map(([n, p, d, f], i) => (
          <div key={n} className={`grid content-start gap-2 rounded-xl p-4 ${i === 2 ? "border-2 border-acc" : "border border-line"}`}>
            <h2 className="text-[19px] font-semibold">{n}</h2><div className="num font-display text-[26px] font-bold">{p}</div>
            <p className="text-[13px] text-mute">{d}</p><ul className="list-disc pl-5 text-sm">{f.map((x) => <li key={x}>{x}</li>)}</ul>
          </div>))}
      </div>
    </>
  );
}
