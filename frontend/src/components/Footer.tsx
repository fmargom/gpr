"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

// SCRUM-141: pie sobrio. No se muestra en el asistente, que ocupa toda la pantalla.
export function Footer() {
  const pathname = usePathname();
  if (pathname === "/" || pathname === "/mapa") return null;
  return (
    <footer className="mt-16 border-t border-rule">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-6 text-sm text-ink-subtle sm:flex-row sm:items-center sm:justify-between sm:px-8">
        <p>
          InvestigaES · Proyecto académico. Datos de portales públicos de investigación y CRIS universitarios; cada ficha
          enlaza a su fuente oficial.
        </p>
        <nav aria-label="Pie" className="flex shrink-0 gap-5">
          <Link href="/universidades" className="hover:text-ink">
            Cobertura
          </Link>
          <Link href="/creditos" className="hover:text-ink">
            Créditos
          </Link>
        </nav>
      </div>
    </footer>
  );
}
