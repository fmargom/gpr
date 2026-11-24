import type { Metadata } from "next";
import { allImageCredits, type CreditEntry } from "@/lib/images";

export const metadata: Metadata = {
  title: "Créditos de imágenes",
  description: "Autoría y licencia de las imágenes usadas en InvestigaES, todas de Wikimedia Commons con licencia libre.",
};

function CreditList({ items }: { items: CreditEntry[] }) {
  return (
    <ul className="grid gap-4 sm:grid-cols-2">
      {items.map((item) => (
        <li key={item.src} className="flex gap-4 rounded-lg border border-line bg-white p-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={item.src} alt="" loading="lazy" className="h-20 w-28 shrink-0 rounded bg-surface object-contain" />
          <div className="min-w-0 text-sm">
            <p className="font-medium text-ink">{item.title}</p>
            <p className="truncate text-muted" title={item.credit.author}>
              Autor: {item.credit.author}
            </p>
            <p className="text-muted">
              Licencia:{" "}
              {item.credit.licenseUrl ? (
                <a href={item.credit.licenseUrl} className="text-brand underline" rel="license noopener">
                  {item.credit.license}
                </a>
              ) : (
                item.credit.license
              )}
            </p>
            <a href={item.credit.sourcePage} className="text-brand underline" rel="noopener">
              Ver en Wikimedia Commons
            </a>
          </div>
        </li>
      ))}
    </ul>
  );
}

export default function CreditsPage() {
  const { universities, areas } = allImageCredits();
  return (
    <div className="mx-auto max-w-4xl px-4 py-10">
      <h1 className="text-2xl font-semibold text-ink">Créditos de imágenes</h1>
      <p className="mt-2 text-muted">
        Todas las imágenes proceden de Wikimedia Commons y se usan con licencia libre (CC0, dominio público, CC BY o
        CC BY-SA). Se han redimensionado y convertido a WebP, sin otras modificaciones.
      </p>
      <section className="mt-8">
        <h2 className="mb-4 text-lg font-semibold text-ink">Universidades</h2>
        <CreditList items={universities} />
      </section>
      <section className="mt-8">
        <h2 className="mb-4 text-lg font-semibold text-ink">Áreas temáticas</h2>
        <CreditList items={areas} />
      </section>
    </div>
  );
}
