"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const ITEMS = [["/", "Mercado"], ["/oportunidades", "Oportunidades"], ["/buscar", "Buscar"], ["/valorar", "Valorar mi auto"], ["/comparar", "Comparar"], ["/planes", "Planes"]] as const;

export function Nav() {
  const path = usePathname();
  const active = (h: string) => (h === "/" ? path === "/" : path.startsWith(h) || (h === "/buscar" && path.startsWith("/auto")));
  return (
    <nav aria-label="Secciones" className="flex flex-1 gap-0.5 overflow-x-auto [scrollbar-width:none]">
      {ITEMS.map(([h, t]) => (
        <Link key={h} href={h} aria-current={active(h) ? "page" : undefined}
          className={`flex-none whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium no-underline ${active(h) ? "bg-ink text-bg" : "text-ink hover:bg-ink/5"}`}>{t}</Link>
      ))}
    </nav>
  );
}
