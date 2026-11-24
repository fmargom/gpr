/**
 * Banco de imágenes con licencia libre (Wikimedia Commons). Los metadatos los genera
 * `uv run --group images python -m pipeline.images` (copia de data/images/ en src/data/images/).
 */
import areasData from "@/data/images/areas.json";
import universitiesData from "@/data/images/universities.json";

export type ImageCredit = {
  author: string;
  license: string;
  licenseUrl: string;
  sourcePage: string;
};

export type CreditedImage = { src: string; alt: string; credit: ImageCredit };

type RawCredit = { author: string; license: string; license_url: string; source_page: string };
type RawUniversity = RawCredit & {
  code: string;
  name: string;
  hero?: string;
  thumb?: string;
  logo?: RawCredit & { src: string };
};
type RawArea = RawCredit & { slug: string; label: string; src: string };

const universities = universitiesData as RawUniversity[];
const areas = areasData as RawArea[];

/** Quita el marcado wiki del autor: «[[User:X|X]]» → «X». */
function cleanAuthor(author: string): string {
  return author.replace(/\[\[(?:[^\]|]*\|)?([^\]]+)\]\]/g, "$1").trim();
}

function toCredit(raw: RawCredit): ImageCredit {
  return { author: cleanAuthor(raw.author), license: raw.license, licenseUrl: raw.license_url, sourcePage: raw.source_page };
}

export type UniversityImages = { hero?: CreditedImage; thumb?: CreditedImage; logo?: CreditedImage };

/** Foto de campus (hero 1600 px y miniatura 600 px) y logotipo de una universidad por su código. */
export function universityImage(code: string): UniversityImages {
  const u = universities.find((x) => x.code.toLowerCase() === code.toLowerCase());
  if (!u) return {};
  const credit = toCredit(u);
  return {
    hero: u.hero ? { src: u.hero, alt: `Campus de ${u.name}`, credit } : undefined,
    thumb: u.thumb ? { src: u.thumb, alt: `Campus de ${u.name}`, credit } : undefined,
    logo: u.logo ? { src: u.logo.src, alt: `Logotipo de ${u.name}`, credit: toCredit(u.logo) } : undefined,
  };
}

/** Raíces de palabras clave (sin tildes, en minúsculas) que llevan a cada área. */
const AREA_KEYWORDS: Record<string, string[]> = {
  "ia-computacion": [
    "inteligencia artificial",
    "machine learning",
    "aprendizaje automatico",
    "computac",
    "informatic",
    "software",
    "datos",
    "algoritm",
    " ia ",
  ],
  energia: ["energ", "solar", "eolic", "fotovolt", "hidrogeno", "bateria", "electric"],
  "salud-biomedicina": ["salud", "medic", "biomedic", "clinic", "farmac", "biolog", "genet", "cancer", "neuro"],
  aeroespacial: ["aeroespacial", "aeronaut", "espacial", "satelit", "aviacion", "aerodinam"],
  agroalimentacion: ["agro", "agricul", "aliment", "cultivo", "ganader", "vitic", "enolog"],
  "medio-ambiente-clima": ["ambient", "clima", "ecolog", "sostenib", "agua", "hidrolog", "biodivers", "residuo"],
  ingenieria: ["ingenier", "mecanic", "industrial", "construcc", "civil", "estructur", "robot", "fabricac"],
  "ciencias-sociales-derecho": ["derecho", "juridic", "social", "econom", "empresa", "politic", "educac", "psicolog"],
  humanidades: ["historia", "filolog", "literat", "arte", "filosof", "lingu", "humanidad", "patrimonio", "arqueolog"],
  "fisica-materiales": ["fisic", "material", "optica", "laser", "quimic", "nanotec", "cuantic", "fotonic"],
  telecomunicaciones: ["telecom", "comunicacion", "redes", "antena", "senal", "5g", "radio", "inalambr"],
  matematicas: ["matemat", "estadist", "algebra", "geometr", "numeric", "optimizac", "probabil"],
};

function normalize(text: string): string {
  return ` ${text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()} `;
}

/** Imagen de un área por slug exacto o, si no, por coincidencia de palabras clave en un texto libre. */
export function areaImage(slugOrText: string): CreditedImage | undefined {
  let area = areas.find((a) => a.slug === slugOrText);
  if (!area) {
    const text = normalize(slugOrText);
    let best = 0;
    for (const a of areas) {
      const hits = (AREA_KEYWORDS[a.slug] ?? []).filter((k) => text.includes(k)).length;
      if (hits > best) {
        best = hits;
        area = a;
      }
    }
  }
  return area ? { src: area.src, alt: area.label, credit: toCredit(area) } : undefined;
}

export type CreditEntry = { src: string; title: string; credit: ImageCredit };

/** Todas las imágenes con su crédito, para la página /creditos. */
export function allImageCredits(): { universities: CreditEntry[]; areas: CreditEntry[] } {
  const uni: CreditEntry[] = [];
  for (const u of universities) {
    if (u.hero) uni.push({ src: u.thumb ?? u.hero, title: `${u.name} · campus`, credit: toCredit(u) });
    if (u.logo) uni.push({ src: u.logo.src, title: `${u.name} · logotipo`, credit: toCredit(u.logo) });
  }
  return {
    universities: uni,
    areas: areas.map((a) => ({ src: a.src, title: a.label, credit: toCredit(a) })),
  };
}
