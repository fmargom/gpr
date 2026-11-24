import type { Metadata } from "next";
import Link from "next/link";
import { Plate, Reveal, RevealItem, Tag } from "@/components/ui";
import { Bouquet } from "@/components/dashboard/Bouquet";
import { CampusPlate } from "@/components/dashboard/CampusPlate";
import { KpiLedger } from "@/components/dashboard/KpiLedger";
import { fetchGroupSpecimens, fetchUniversities, fetchUniversityStats } from "@/components/dashboard/data";
import { universityImage } from "@/lib/images";
import { UNIVERSITIES } from "@/lib/labels";
import type { UniversitySummary } from "@/types/domain";

// SCRUM-119: índice de universidades como herbarios. Datos de la API (/universities + /stats) y Supabase.
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Universidades",
  description: "Los herbarios de investigación de cada universidad: grupos, líneas, investigadores y especímenes.",
};

export default async function UniversitiesPage() {
  const fromApi = await fetchUniversities();
  const universities: Pick<UniversitySummary, "code" | "name" | "city" | "image_credit">[] =
    fromApi && fromApi.length > 0
      ? fromApi
      : UNIVERSITIES.map((u) => ({ code: u.code, name: u.name, city: u.city, image_credit: null }));

  const details = await Promise.all(
    universities.map(async (u) => {
      const [stats, groups] = await Promise.all([fetchUniversityStats(u.code), fetchGroupSpecimens(u.code, 3)]);
      return { u, stats, groups };
    }),
  );
  const apiDown = fromApi === null;

  return (
    <div className="mx-auto max-w-[88rem] px-4 pt-10 pb-20 sm:px-8 sm:pt-16">
      <header className="grid gap-6 border-b border-ink pb-10 lg:grid-cols-12">
        <p className="folio lg:col-span-3">Colección · {String(universities.length).padStart(2, "0")} herbarios</p>
        <div className="lg:col-span-9">
          <h1 className="font-display text-display font-light tracking-[-0.03em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_50]">
            Un herbario por <em className="text-minium">universidad</em>
          </h1>
          <p className="mt-6 max-w-[60ch] text-lg leading-relaxed text-ink-muted">
            Cada lámina reúne lo que hemos catalogado de una universidad: sus grupos, líneas e investigadores, y un
            ramillete con los especímenes de sus grupos más activos. Los recuentos salen de los portales oficiales.
          </p>
          {apiDown && (
            <p className="mt-6">
              <Tag tone="oxide">Cifras no disponibles ahora mismo</Tag>
              <span className="ml-3 text-sm text-ink-muted">El servicio de datos está despertando; recarga en un minuto.</span>
            </p>
          )}
        </div>
      </header>

      <Reveal as="ol" className="mt-12 grid gap-x-6 gap-y-14 md:grid-cols-2 xl:grid-cols-3">
        {details.map(({ u, stats, groups }, i) => {
          const img = universityImage(u.code);
          return (
            <RevealItem as="li" key={u.code}>
              <Plate
                interactive
                folio={
                  <span className="flex justify-between gap-4">
                    <span>Lámina {String(i + 1).padStart(2, "0")}</span>
                    <span className="tabular">{u.code}</span>
                  </span>
                }
                className="flex h-full flex-col"
              >
                <CampusPlate image={img.thumb ?? img.hero} fallbackCredit={u.image_credit} sizes="(min-width: 1280px) 28vw, (min-width: 768px) 45vw, 100vw" />
                <h2 className="mt-6 font-display text-3xl leading-[1.05] font-light tracking-[-0.02em] text-balance">
                  <Link
                    href={`/universidades/${u.code.toLowerCase()}`}
                    className="after:absolute after:inset-0 hover:text-prussian focus-visible:text-prussian"
                  >
                    {u.name}
                  </Link>
                </h2>
                <p className="folio mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
                  <span>{u.city}</span>
                  {stats?.coverage && stats.kpis.researchers === 0 && <Tag tone="oxide">Sin miembros publicados</Tag>}
                  {stats?.coverage && stats.kpis.researchers > 0 && stats.coverage.groups_with_publications === 0 && (
                    <Tag tone="oxide">Sin publicaciones aún</Tag>
                  )}
                </p>
                <div className="mt-6 grid grid-cols-[1fr_auto] items-end gap-6">
                  <KpiLedger kpis={stats?.kpis} />
                  <Bouquet groups={groups} className="w-36" />
                </div>
                <p className="mt-auto pt-6 text-sm text-ink-muted">
                  <span aria-hidden>→ </span>Abrir el herbario
                </p>
              </Plate>
            </RevealItem>
          );
        })}
      </Reveal>

      <p className="folio mt-14 max-w-[68ch] leading-relaxed">
        «—» = dato no disponible en la fuente o aún no enlazado. Recuentos de grupos activos y no duplicados. La UGR no
        publica los miembros de sus grupos y de la UPV solo constan los responsables de proyecto; las publicaciones
        de OpenAlex se enlazan por nombre y ORCID (en torno a la mitad de los investigadores tiene coincidencia). Fotos con licencia libre: ver <Link href="/creditos" className="underline underline-offset-2 hover:text-ink">créditos</Link>.
      </p>
    </div>
  );
}
