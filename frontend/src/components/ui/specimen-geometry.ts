import { hashSeed, prng } from "./cn";

/**
 * Geometría pura del espécimen (sin React). Determinista: mismos datos ⇒ mismo dibujo,
 * en servidor y cliente. Reglas de mapeo documentadas en DESIGN.md §7.
 */

export type SpecimenData = {
  /** Semilla: id del grupo. */
  id: string | number;
  /** Nº de líneas de investigación → hojas (y pétalos si está en flor). */
  lines: number;
  /** Nº de investigadores → raíces. */
  researchers: number;
  /** Nº de publicaciones → anillos (nudos) del tallo. */
  publications: number;
  /** ODS dominante (1-17) → familia de color. */
  sdg?: number | null;
  /** Actividad reciente → en flor (true) o en reposo/botón (false). */
  active?: boolean;
};

export type Family = "chlorophyll" | "moss" | "ochre" | "oxide";

export const SDG_FAMILY: Record<number, Family> = {
  6: "chlorophyll", 7: "chlorophyll", 13: "chlorophyll", 14: "chlorophyll", 15: "chlorophyll",
  2: "moss", 11: "moss", 12: "moss", 17: "moss",
  4: "ochre", 8: "ochre", 9: "ochre",
  1: "oxide", 3: "oxide", 5: "oxide", 10: "oxide", 16: "oxide",
};

export function familyOf(sdg?: number | null): Family {
  return (sdg && SDG_FAMILY[sdg]) || "chlorophyll";
}

export const W = 240;
export const H = 340;
const GROUND = 252;
const CX = 120;

type Pt = { x: number; y: number };
const r1 = (n: number) => Math.round(n * 10) / 10;
const clamp = (n: number, a: number, b: number) => Math.max(a, Math.min(b, n));

export type Geometry = {
  family: Family;
  stem: string;
  rings: string[];
  leaves: { body: string; veins: string; key: string }[];
  roots: { d: string; w: number }[];
  flower: { petals: string[]; center: Pt; stamens: string } | null;
  bud: { body: string; sepals: string } | null;
  tapes: { x: number; y: number; w: number; h: number; rot: number }[];
  counts: { leaves: number; roots: number; rings: number; petals: number };
};

export function buildSpecimen(data: SpecimenData): Geometry {
  const rnd = prng(hashSeed(data.id));
  const R = (a: number, b: number) => a + (b - a) * rnd();

  const nLeaves = clamp(Math.round(data.lines), 1, 12);
  const nRoots = clamp(Math.round(Math.sqrt(Math.max(0, data.researchers)) * 1.6), 2, 13);
  const nRings = clamp(Math.ceil(Math.log2(Math.max(0, data.publications) + 1)), 0, 11);
  const active = data.active ?? true;
  const nPetals = active ? 5 + (nLeaves % 4) : 0;

  // ---- Tallo: Bézier cúbica con leve deriva
  const top: Pt = { x: CX + R(-16, 16), y: R(66, 84) };
  const c1: Pt = { x: CX + R(-22, 22), y: GROUND - 70 };
  const c2: Pt = { x: top.x + R(-18, 18), y: top.y + 70 };
  const base: Pt = { x: CX, y: GROUND };
  const at = (t: number): Pt => {
    const u = 1 - t;
    return {
      x: u * u * u * base.x + 3 * u * u * t * c1.x + 3 * u * t * t * c2.x + t * t * t * top.x,
      y: u * u * u * base.y + 3 * u * u * t * c1.y + 3 * u * t * t * c2.y + t * t * t * top.y,
    };
  };
  const tangent = (t: number) => {
    const a = at(Math.max(0, t - 0.01));
    const b = at(Math.min(1, t + 0.01));
    return Math.atan2(b.y - a.y, b.x - a.x);
  };
  const stem = `M${r1(base.x)} ${r1(base.y)}C${r1(c1.x)} ${r1(c1.y)} ${r1(c2.x)} ${r1(c2.y)} ${r1(top.x)} ${r1(top.y)}`;

  // ---- Anillos / nudos del tallo (publicaciones, escala log2)
  const rings: string[] = [];
  for (let i = 0; i < nRings; i++) {
    const t = 0.08 + (0.8 * (i + 0.5)) / Math.max(nRings, 1);
    const p = at(t);
    const a = tangent(t) + Math.PI / 2;
    const half = 3.2 - t * 1.2;
    const dx = Math.cos(a) * half;
    const dy = Math.sin(a) * half;
    // doble trazo corto, como el nudo de una caña
    rings.push(
      `M${r1(p.x - dx)} ${r1(p.y - dy)}L${r1(p.x + dx)} ${r1(p.y + dy)}` +
        `M${r1(p.x - dx * 0.8)} ${r1(p.y - dy * 0.8 - 1.6)}L${r1(p.x + dx * 0.8)} ${r1(p.y + dy * 0.8 - 1.6)}`,
    );
  }

  // ---- Hojas (líneas de investigación), alternas
  const leaves: Geometry["leaves"] = [];
  const startSide = rnd() > 0.5 ? 1 : -1;
  for (let i = 0; i < nLeaves; i++) {
    const t = 0.14 + (0.72 * (i + R(0.2, 0.8))) / nLeaves;
    const p = at(t);
    const side = i % 2 === 0 ? startSide : -startSide;
    const stemA = tangent(t); // apunta hacia arriba (≈ -90°)
    const ang = stemA + side * R(0.75, 1.15); // abre 43°-66° respecto al tallo
    const len = R(40, 62) * (1 - 0.38 * t);
    const w = len * R(0.2, 0.32);
    const tip = R(0.94, 1.02);
    const asym = R(0.85, 1.1);
    const body =
      `M0 0C${r1(len * 0.28)} ${r1(-w * asym)} ${r1(len * 0.72)} ${r1(-w * 0.85)} ${r1(len * tip)} 0` +
      `C${r1(len * 0.7)} ${r1(w * 0.8)} ${r1(len * 0.3)} ${r1(w)} 0 0Z`;
    let veins = `M0 0Q${r1(len * 0.5)} ${r1(-w * 0.08)} ${r1(len * tip * 0.97)} 0`;
    const nv = 3 + Math.floor(rnd() * 3);
    for (let v = 0; v < nv; v++) {
      const x = len * (0.16 + (0.62 * v) / nv);
      const reach = w * (0.75 - (0.4 * v) / nv);
      veins += `M${r1(x)} 0Q${r1(x + len * 0.06)} ${r1(-reach * 0.6)} ${r1(x + len * 0.15)} ${r1(-reach)}`;
      veins += `M${r1(x)} 0Q${r1(x + len * 0.06)} ${r1(reach * 0.6)} ${r1(x + len * 0.15)} ${r1(reach)}`;
    }
    const tr = `translate(${r1(p.x)} ${r1(p.y)}) rotate(${r1((ang * 180) / Math.PI)})`;
    leaves.push({ body: `${tr}|${body}`, veins: `${tr}|${veins}`, key: `l${i}` });
  }

  // ---- Raíces (investigadores)
  const roots: Geometry["roots"] = [];
  for (let i = 0; i < nRoots; i++) {
    const spread = nRoots === 1 ? 0 : -1 + (2 * i) / (nRoots - 1);
    let a = Math.PI / 2 + spread * R(0.9, 1.25); // hacia abajo
    const len = R(34, 76) * (1 - Math.abs(spread) * 0.3);
    let x = CX + spread * R(0, 4);
    let y = GROUND + 1;
    let d = `M${r1(x)} ${r1(y)}`;
    const segs = 4;
    for (let s = 0; s < segs; s++) {
      const step = len / segs;
      a += R(-0.35, 0.35);
      const mx = x + Math.cos(a) * step * 0.5 + R(-2, 2);
      const my = y + Math.sin(a) * step * 0.5;
      x += Math.cos(a) * step;
      y += Math.sin(a) * step;
      d += `Q${r1(mx)} ${r1(my)} ${r1(x)} ${r1(y)}`;
      // raicillas
      if (s > 0 && rnd() > 0.55) {
        const b = a + (rnd() > 0.5 ? 1 : -1) * R(0.5, 1);
        const bl = step * R(0.6, 1.1);
        roots.push({
          d: `M${r1(x)} ${r1(y)}Q${r1(x + Math.cos(b) * bl * 0.5 + R(-2, 2))} ${r1(y + Math.sin(b) * bl * 0.5)} ${r1(x + Math.cos(b) * bl)} ${r1(y + Math.sin(b) * bl)}`,
          w: 0.5,
        });
      }
    }
    roots.unshift({ d, w: 0.85 });
  }

  // ---- Flor o botón en el ápice
  const apexA = tangent(1);
  let flower: Geometry["flower"] = null;
  let bud: Geometry["bud"] = null;
  if (active) {
    const plen = R(17, 23);
    const pw = plen * R(0.34, 0.46);
    const rot0 = R(0, 360);
    const petals: string[] = [];
    for (let k = 0; k < nPetals; k++) {
      const deg = rot0 + (360 * k) / nPetals + R(-6, 6);
      const l = plen * R(0.9, 1.08);
      petals.push(
        `translate(${r1(top.x)} ${r1(top.y)}) rotate(${r1(deg)})|M3 0C${r1(l * 0.35)} ${r1(-pw)} ${r1(l * 0.9)} ${r1(-pw * 0.8)} ${r1(l)} 0C${r1(l * 0.9)} ${r1(pw * 0.8)} ${r1(l * 0.35)} ${r1(pw)} 3 0Z`,
      );
    }
    let stamens = "";
    for (let k = 0; k < 7; k++) {
      const a = (Math.PI * 2 * k) / 7 + R(-0.2, 0.2);
      const l = R(6, 9);
      stamens += `M${r1(top.x)} ${r1(top.y)}L${r1(top.x + Math.cos(a) * l)} ${r1(top.y + Math.sin(a) * l)}`;
    }
    flower = { petals, center: top, stamens };
  } else {
    const deg = (apexA * 180) / Math.PI;
    const tr = `translate(${r1(top.x)} ${r1(top.y)}) rotate(${r1(deg)})`;
    const bl = R(15, 20);
    const bw = bl * 0.36;
    bud = {
      body: `${tr}|M0 0C${r1(bl * 0.15)} ${r1(-bw)} ${r1(bl * 0.7)} ${r1(-bw * 0.9)} ${r1(bl)} 0C${r1(bl * 0.7)} ${r1(bw * 0.9)} ${r1(bl * 0.15)} ${r1(bw)} 0 0Z`,
      sepals: `${tr}|M0 0Q${r1(bl * 0.3)} ${r1(-bw * 1.5)} ${r1(bl * 0.5)} ${r1(-bw * 1.2)}M0 0Q${r1(bl * 0.3)} ${r1(bw * 1.5)} ${r1(bl * 0.5)} ${r1(bw * 1.2)}`,
    };
  }

  // ---- Cintas de montaje (papel engomado sobre el tallo)
  const tp = at(R(0.32, 0.46));
  const tapes = [
    { x: r1(tp.x - 13), y: r1(tp.y - 4), w: 26, h: 8, rot: r1(R(-9, 9)) },
    { x: CX - 15, y: GROUND - 14, w: 30, h: 8, rot: r1(R(-7, 7)) },
  ];

  return {
    family: familyOf(data.sdg),
    stem,
    rings,
    leaves,
    roots,
    flower,
    bud,
    tapes,
    counts: { leaves: nLeaves, roots: nRoots, rings: nRings, petals: nPetals },
  };
}

/** Separa "transform|d" en sus partes. */
export function split(td: string): { transform: string; d: string } {
  const [transform, d] = td.split("|");
  return { transform, d };
}

export const GROUND_Y = GROUND;
