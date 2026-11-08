import Link from "next/link";
import { SearchBox } from "@/components/SearchBox";
import { EXAMPLE_QUERIES, UNIVERSITIES } from "@/lib/labels";

// SCRUM-62: página de inicio con buscador.
const VALUE_PROPS = [
  {
    title: "Tres universidades, una búsqueda",
    text: "Grupos, institutos y líneas de la UPV, la Universitat de València y la UC3M en un solo lugar.",
  },
  {
    title: "Resultados explicables",
    text: "Cada resultado indica en qué campos coincide tu consulta y qué líneas de investigación encajan mejor.",
  },
  {
    title: "Siempre con la fuente oficial",
    text: "Todas las fichas enlazan a la página oficial de la universidad de la que se han obtenido los datos.",
  },
];

export default function HomePage() {
  return (
    <>
      <section className="border-b border-line bg-gradient-to-b from-brand-soft/60 to-white">
        <div className="mx-auto max-w-3xl px-4 pb-14 pt-12 text-center sm:pt-20">
          <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-5xl">
            Encuentra el grupo de investigación que buscas
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-base text-muted sm:text-lg">
            Describe tu tema y te mostramos los grupos y líneas de investigación que trabajan en él en{" "}
            {UNIVERSITIES.map((u) => u.code)
              .join(", ")
              .replace(/, ([^,]*)$/, " y $1")}
            .
          </p>
          <div className="mt-8 text-left">
            <SearchBox autoFocus />
          </div>
          <p className="mt-3 text-sm text-muted">
            ¿Prefieres contarlo con tus palabras?{" "}
            <Link href="/chat" className="font-medium text-brand hover:underline">
              Habla con el asistente →
            </Link>
          </p>
          <div className="mt-5">
            <p className="text-sm text-subtle">Prueba con:</p>
            <ul className="mt-2 flex flex-wrap justify-center gap-2">
              {EXAMPLE_QUERIES.map((q) => (
                <li key={q}>
                  <Link
                    href={`/explorar?${new URLSearchParams({ q })}`}
                    className="inline-block rounded-full border border-line bg-white px-3 py-1.5 text-sm text-ink transition-colors hover:border-brand hover:text-brand-strong"
                  >
                    {q}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section aria-labelledby="valor" className="mx-auto max-w-6xl px-4 py-12">
        <h2 id="valor" className="sr-only">
          Qué ofrece
        </h2>
        <ul className="grid gap-4 sm:grid-cols-3">
          {VALUE_PROPS.map((v) => (
            <li key={v.title} className="rounded-xl border border-line p-5">
              <h3 className="font-semibold text-ink">{v.title}</h3>
              <p className="mt-2 text-sm text-muted">{v.text}</p>
            </li>
          ))}
        </ul>
        <p className="mt-6 text-sm text-subtle">
          Nota: la UPV publica sus líneas por estructura (institutos, departamentos y centros), no por grupo; por eso
          algunos resultados son institutos o departamentos.
        </p>
      </section>
    </>
  );
}
