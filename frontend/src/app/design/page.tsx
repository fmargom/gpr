import type { Metadata } from "next";
import {
  Button,
  ButtonLink,
  catalogCode,
  GerminatingPlate,
  HerbariumLabel,
  Plate,
  PhraseSearch,
  Reveal,
  RevealItem,
  Section,
  SpecimenLoupe,
  Stat,
  StatRow,
  Tabs,
  Tag,
  ThemeToggle,
  type SpecimenData,
} from "@/components/ui";

// Página oculta: catálogo vivo del design system Herbario (SCRUM-96). Ver /DESIGN.md.
export const metadata: Metadata = {
  title: "Herbario · design system",
  robots: { index: false, follow: false },
};

type Sample = SpecimenData & { name: string; uni: string; uniName: string; area: string; retrieved: string; url: string };

const SAMPLES: Sample[] = [
  { id: "upv-ia-42", name: "Grupo de Visión por Computador y Aprendizaje", uni: "UPV", uniName: "Universitat Politècnica de València", area: "Inteligencia Artificial", lines: 7, researchers: 24, publications: 310, sdg: 9, active: true, retrieved: "2026-10-14", url: "https://www.upv.es" },
  { id: "uv-bio-117", name: "Ecología de Humedales Mediterráneos", uni: "UV", uniName: "Universitat de València", area: "Biología Ambiental", lines: 4, researchers: 9, publications: 64, sdg: 15, active: true, retrieved: "2026-10-02", url: "https://www.uv.es" },
  { id: "uc3m-salud-8", name: "Bioingeniería y Dispositivos Médicos", uni: "UC3M", uniName: "Universidad Carlos III de Madrid", area: "Salud Digital", lines: 9, researchers: 38, publications: 520, sdg: 3, active: true, retrieved: "2026-09-21", url: "https://www.uc3m.es" },
  { id: "uv-hist-3", name: "Historia Social del Mundo Rural", uni: "UV", uniName: "Universitat de València", area: "Historia Moderna", lines: 2, researchers: 5, publications: 12, sdg: 4, active: false, retrieved: "2026-08-30", url: "https://www.uv.es" },
  { id: "upv-urb-77", name: "Laboratorio de Ciudades Resilientes", uni: "UPV", uniName: "Universitat Politècnica de València", area: "Urbanismo Sostenible", lines: 5, researchers: 14, publications: 140, sdg: 11, active: false, retrieved: "2026-10-09", url: "https://www.upv.es" },
  { id: "uc3m-eco-21", name: "Economía de la Desigualdad", uni: "UC3M", uniName: "Universidad Carlos III de Madrid", area: "Economía Aplicada", lines: 11, researchers: 3, publications: 1, sdg: 10, active: true, retrieved: "2026-10-17", url: "https://www.uc3m.es" },
];

const COLORS = [
  { token: "paper", light: "#F4F1EA", dark: "#10151D", use: "Fondo de página" },
  { token: "paper-deep", light: "#EAE5DA", dark: "#171E28", use: "Lámina / superficie" },
  { token: "ink", light: "#161B26", dark: "#E8E4DA", use: "Texto, trazo", ratio: "15.3 · 14.4" },
  { token: "ink-muted", light: "#454C5A", dark: "#B8BCC4", use: "Texto secundario", ratio: "7.6 · 9.6" },
  { token: "ink-subtle", light: "#5F6674", dark: "#8F95A0", use: "Folios, metadatos", ratio: "5.1 · 6.1" },
  { token: "rule", light: "#CDC6B6", dark: "#2A3442", use: "Filetes, bordes" },
  { token: "prussian", light: "#1D4E89", dark: "#7FA8DB", use: "Marca: enlaces, foco, datos", ratio: "7.4 · 7.4" },
  { token: "minium", light: "#A63D0B", dark: "#F08A4B", use: "CTA y énfasis", ratio: "5.7 · 7.4" },
  { token: "oxide", light: "#A12C2B", dark: "#F0877F", use: "Avisos, errores", ratio: "6.4 · 7.4" },
];

const nums = "0123456789";

export default function DesignPage() {
  return (
    <div className="mx-auto max-w-[88rem] px-4 sm:px-8">
      {/* ---------- Portada ---------- */}
      <header className="grid-lines relative -mx-4 border-b border-ink px-4 pb-14 pt-10 sm:-mx-8 sm:px-8 sm:pb-20 sm:pt-14">
        <div className="flex items-center justify-between gap-4">
          <p className="folio text-ink-subtle">InvestigaES · Design system · v1.0 · nov 2026</p>
          <ThemeToggle />
        </div>
        <div className="mt-16 grid gap-10 lg:grid-cols-12 lg:items-end">
          <h1 className="font-display text-display-xl font-light tracking-[-0.035em] text-balance [font-variation-settings:'opsz'_144,'SOFT'_50,'WONK'_1] lg:col-span-8">
            Cada grupo,
            <br />
            <em className="text-minium">un espécimen.</em>
          </h1>
          <div className="lg:col-span-4">
            <SpecimenLoupe data={SAMPLES[2]} figure="0" annotated className="mx-auto max-w-[18rem]" />
          </div>
        </div>
        <p className="mt-10 max-w-[56ch] text-lg leading-relaxed text-ink-muted">
          El herbario de la investigación española. Papel de cianotipo, tinta azulada, azul de Prusia como marca y minio naranja para lo que hay que hacer.
          Esta página es el catálogo vivo del sistema; las reglas completas están en <code className="font-mono text-[0.9em]">DESIGN.md</code>.
        </p>
      </header>

      <div className="pt-16">
        {/* ---------- 01 Color ---------- */}
        <Section number={1} kicker="Color" id="color" title="Papel, tinta, azul de Prusia y un trazo de minio." intro="Contrastes WCAG medidos contra el papel en claro · lámpara. Ningún degradado decorativo; la profundidad es un filete.">
          <Reveal as="ul" className="grid grid-cols-2 gap-px border border-rule bg-rule sm:grid-cols-4">
            {COLORS.map((c) => (
              <RevealItem as="li" key={c.token} className="bg-paper p-4">
                <div className="flex h-20 overflow-hidden border border-rule">
                  <span className="flex-1" style={{ background: c.light }} />
                  <span className="flex-1" style={{ background: c.dark }} />
                </div>
                <p className="mt-3 font-mono text-sm">{c.token}</p>
                <p className="tabular font-mono text-xs text-ink-subtle">
                  {c.light} / {c.dark}
                </p>
                <p className="mt-1 text-sm text-ink-muted">{c.use}</p>
                {c.ratio && <p className="folio mt-2 text-prussian">AA {c.ratio}</p>}
              </RevealItem>
            ))}
          </Reveal>
        </Section>

        {/* ---------- 02 Tipografía ---------- */}
        <Section number={2} kicker="Tipografía" id="tipo" title="Tres voces: el editor, el redactor y la máquina de escribir.">
          <div className="space-y-12">
            <div className="grid gap-4 border-b border-rule pb-10 md:grid-cols-12">
              <p className="folio text-ink-subtle md:col-span-3">Fraunces · display · 300</p>
              <p className="font-display text-display font-light tracking-[-0.03em] [font-variation-settings:'opsz'_144,'SOFT'_50] md:col-span-9">
                Líneas que <em>echan raíces</em>
              </p>
            </div>
            <div className="grid gap-4 border-b border-rule pb-10 md:grid-cols-12">
              <p className="folio text-ink-subtle md:col-span-3">Hanken Grotesk · texto · 400</p>
              <p className="max-w-[62ch] text-lg leading-relaxed md:col-span-9">
                Cada ficha enlaza a su fuente oficial. InvestigaES no inventa grupos ni cifras: recolecta, cataloga y cita. El texto corrido nunca supera 68 caracteres por línea ni baja de 16 px.
              </p>
            </div>
            <div className="grid gap-4 md:grid-cols-12">
              <p className="folio text-ink-subtle md:col-span-3">IBM Plex Mono · cifras y folios</p>
              <div className="md:col-span-9">
                <p className="tabular font-mono text-4xl tracking-tight">{nums}</p>
                <p className="folio mt-3">UPV·IA·0042 — recol. 14 oct 2026 — ODS 09</p>
              </div>
            </div>
          </div>
        </Section>

        {/* ---------- 03 Retícula ---------- */}
        <Section number={3} kicker="Retícula" id="reticula" title="Doce columnas, medianil de 24 px, márgenes que respiran." intro="La retícula se deja ver: filetes a tinta entre secciones, índice en las 3 primeras columnas, contenido en las 9 restantes.">
          <div className="grid-lines grid h-40 grid-cols-12 gap-6 border border-rule">
            {Array.from({ length: 12 }, (_, i) => (
              <span key={i} className="folio flex items-end justify-center pb-2 text-ink-subtle">
                {String(i + 1).padStart(2, "0")}
              </span>
            ))}
          </div>
          <div className="mt-8 flex flex-wrap items-end gap-4">
            {[4, 8, 12, 16, 24, 32, 48, 64, 96].map((s) => (
              <div key={s} className="text-center">
                <span className="block bg-ink" style={{ width: s, height: s }} />
                <span className="tabular mt-2 block font-mono text-xs text-ink-subtle">{s}</span>
              </div>
            ))}
          </div>
        </Section>

        {/* ---------- 04 Componentes ---------- */}
        <Section number={4} kicker="Componentes" id="componentes" title="Piezas de herbario.">
          <div className="space-y-16">
            <div>
              <p className="folio mb-5 text-ink-subtle">4.1 Botones</p>
              <div className="flex flex-wrap items-center gap-4">
                <Button arrow>Buscar grupos</Button>
                <Button variant="ink">Comparar</Button>
                <ButtonLink href="/explorar" variant="quiet" arrow>
                  Ver el catálogo
                </ButtonLink>
                <Button size="sm" variant="ink">Pequeño</Button>
                <Button size="lg" arrow>Grande</Button>
                <Button disabled>Deshabilitado</Button>
              </div>
            </div>
            <div>
              <p className="folio mb-5 text-ink-subtle">4.2 Etiquetas</p>
              <div className="flex flex-wrap gap-2">
                <Tag tone="prussian">ODS 15 · Vida terrestre</Tag>
                <Tag>Inteligencia artificial</Tag>
                <Tag tone="ink">Convocatoria abierta</Tag>
                <Tag tone="oxide">Dato no verificado</Tag>
              </div>
            </div>
            <div>
              <p className="folio mb-5 text-ink-subtle">4.3 Buscador-frase</p>
              <PhraseSearch action="/explorar" suggestions={["microplásticos en el Mediterráneo", "visión por computador", "historia rural"]} />
            </div>
            <div>
              <p className="folio mb-5 text-ink-subtle">4.4 Cifras</p>
              <StatRow>
                <Stat value={1284} label="Grupos" size="lg" />
                <Stat value={4310} label="Líneas" size="lg" />
                <Stat value={9876} label="Investigadores" size="lg" />
                <Stat value="3" label="Universidades" size="lg" note="UPV · UV · UC3M" />
              </StatRow>
            </div>
            <div>
              <p className="folio mb-5 text-ink-subtle">4.5 Pestañas</p>
              <Tabs
                label="Secciones del grupo"
                items={[
                  { id: "lineas", label: "Líneas", count: 7, content: <p className="max-w-[60ch] text-ink-muted">Siete líneas activas, cada una es una hoja del espécimen.</p> },
                  { id: "personas", label: "Personas", count: 24, content: <p className="max-w-[60ch] text-ink-muted">Veinticuatro investigadores: raíces de la planta.</p> },
                  { id: "pubs", label: "Publicaciones", count: 310, content: <p className="max-w-[60ch] text-ink-muted">Cada duplicación del número de publicaciones añade un anillo al tallo.</p> },
                ]}
              />
            </div>
            <div className="grid gap-6 md:grid-cols-2">
              <div>
                <p className="folio mb-5 text-ink-subtle">4.6 Lámina</p>
                <Plate folio="Lámina · interactiva" interactive>
                  <h3 className="font-display text-2xl leading-tight">Ecología de Humedales Mediterráneos</h3>
                  <p className="mt-2 text-ink-muted">Universitat de València · Biología Ambiental</p>
                  <div className="mt-4 flex gap-2">
                    <Tag tone="prussian">ODS 15</Tag>
                    <Tag>4 líneas</Tag>
                  </div>
                </Plate>
              </div>
              <div>
                <p className="folio mb-5 text-ink-subtle">4.7 Germinando (carga)</p>
                <GerminatingPlate />
              </div>
            </div>
          </div>
        </Section>

        {/* ---------- 05 Especímenes ---------- */}
        <Section
          number={5}
          kicker="Especímenes"
          id="especimenes"
          title="Seis láminas, seis grupos distintos."
          intro="Hojas = líneas · raíces = investigadores · anillos = publicaciones (log₂) · color = ODS dominante · flor = actividad reciente. Pasa el ratón para usar la lupa."
        >
          <Reveal className="grid gap-x-6 gap-y-16 sm:grid-cols-2 lg:grid-cols-3">
            {SAMPLES.map((s, i) => (
              <RevealItem key={s.id}>
                <div className="relative border border-rule bg-paper-deep px-6 pb-6 pt-8">
                  <SpecimenLoupe data={s} figure={i + 1} annotated className="mx-auto max-w-[15rem]" />
                  <HerbariumLabel
                    className="-mb-12 ml-auto mt-4 w-[88%] sm:-mr-3"
                    code={catalogCode(s.uni, s.area, i * 37 + 4)}
                    name={s.name}
                    university={s.uniName}
                    area={s.area}
                    retrievedAt={s.retrieved}
                    sourceUrl={s.url}
                  />
                </div>
              </RevealItem>
            ))}
          </Reveal>
        </Section>

        {/* ---------- 06 Movimiento ---------- */}
        <Section number={6} kicker="Movimiento" id="movimiento" title="Se mueve como la tinta: despacio al entrar, rápido al responder." className="border-b-0">
          <dl className="grid gap-6 sm:grid-cols-3">
            {[
              ["Dibujado", "2,4 s", "Trazo de raíces → tallo → hojas → flor. Una vez por elemento."],
              ["Entrada", "600 ms · 70 ms stagger", "Desplazamiento de 14 px + opacidad, curva ease-leaf."],
              ["Respuesta", "200 ms", "Hover y foco: color y filete. Nunca escala ni brillo."],
            ].map(([t, d, n]) => (
              <div key={t} className="border-t border-ink pt-3">
                <dt className="folio text-ink-subtle">{t}</dt>
                <dd className="tabular mt-2 font-mono text-2xl">{d}</dd>
                <dd className="mt-2 text-sm text-ink-muted">{n}</dd>
              </div>
            ))}
          </dl>
        </Section>
      </div>
    </div>
  );
}
