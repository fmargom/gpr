import Link from "next/link";
import { Mark, NAV } from "./Brand";

// SCRUM-115: pie Herbario, a modo de colofón de libro científico.
export function Footer() {
  return (
    <footer className="mt-auto border-t border-ink bg-paper-deep text-ink">
      <div className="mx-auto max-w-[88rem] px-4 pt-12 pb-8 sm:px-8">
        <div className="grid gap-10 lg:grid-cols-12 lg:gap-6">
          <div className="lg:col-span-5">
            <Link href="/" className="inline-flex items-center gap-3" aria-label="GPR, inicio">
              <Mark className="h-10 w-8" />
              <span className="font-display text-3xl font-light tracking-[-0.02em] [font-variation-settings:'opsz'_72,'SOFT'_50]">
                GPR
              </span>
            </Link>
            <p className="mt-4 max-w-[40ch] text-ink-muted">
              El herbario de la investigación universitaria: cada grupo, un espécimen catalogado con su fuente oficial.
            </p>
          </div>

          <nav aria-label="Pie" className="lg:col-span-3">
            <p className="folio text-ink-subtle">Índice</p>
            <ul className="mt-3 space-y-2">
              <li>
                <Link href="/" className="hover:text-chlorophyll">Portada</Link>
              </li>
              {NAV.map((n) => (
                <li key={n.href}>
                  <Link href={n.href} className="hover:text-chlorophyll">{n.label}</Link>
                </li>
              ))}
              <li>
                <Link href="/creditos" className="hover:text-chlorophyll">Créditos de imágenes</Link>
              </li>
            </ul>
          </nav>

          <div className="lg:col-span-4">
            <p className="folio text-ink-subtle">Procedencia de los datos</p>
            <p className="mt-3 max-w-[44ch] text-ink-muted">
              Portales públicos de investigación de las universidades y CRIS institucionales. Cada ficha enlaza a su
              fuente oficial y muestra la fecha de recolección.
            </p>
            <Link href="/universidades" className="mt-3 inline-block text-sm underline decoration-rule underline-offset-4 hover:decoration-chlorophyll">
              Ver universidades incluidas
            </Link>
          </div>
        </div>

        <div className="mt-12 flex flex-col gap-2 border-t border-rule pt-4 sm:flex-row sm:justify-between">
          <p className="folio text-ink-subtle">Herbarium GPR · Proyecto académico · Datos públicos</p>
          <p className="folio text-ink-subtle">Compuesto en Fraunces, Hanken Grotesk e IBM Plex Mono</p>
        </div>
      </div>
    </footer>
  );
}
