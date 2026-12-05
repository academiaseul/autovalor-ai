import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "AutoValor AI", template: "%s · AutoValor AI" },
  description: "Inteligencia para comprar y vender mejor: valor de mercado, oportunidades y riesgos de autos usados en Chile.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es-CL">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@600;700&family=Inter:wght@400;500;600&display=swap" />
        <style>{`:root{--font-display:"Inter Tight";--font-text:"Inter"}`}</style>
      </head>
      <body>
        <header className="sticky top-0 z-20 bg-steel">
          <div className="mx-auto flex max-w-page items-center gap-5 px-[max(3vw,16px)] py-2.5">
            <Link href="/" className="flex flex-none items-center gap-2 font-display text-lg font-bold tracking-tight text-ink no-underline">
              <i className="grid h-[22px] w-[22px] place-items-center rounded-md bg-ink"><i className="h-2 w-2 rounded-full bg-[#e8251a]" /></i>
              AutoValor AI <small className="hidden font-sans text-xs font-medium text-mute lg:inline">Inteligencia para comprar y vender mejor</small>
            </Link>
            <Nav />
          </div>
        </header>
        <main className="mx-auto max-w-page px-[max(3vw,16px)] pb-16 pt-5">{children}</main>
        <footer className="border-t border-line px-[max(3vw,16px)] py-6 text-[13px] text-mute">
          <div className="mx-auto max-w-page">Los valores son estimaciones de precio de publicación basadas en avisos comparables; no son precios de transacción confirmados.</div>
        </footer>
      </body>
    </html>
  );
}
