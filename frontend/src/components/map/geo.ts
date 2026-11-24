/**
 * Geografía del atlas (SCRUM-121): contorno de España simplificado a mano (~70 vértices, lon/lat) y una
 * proyección equirectangular corregida a 40° N. Sin teselas ni librerías: el mapa es tinta sobre papel.
 * Canarias se dibuja en un recuadro abajo a la izquierda, como en los atlas impresos.
 */

type LL = [number, number];

const PENINSULA: LL[] = [
  [-8.87, 41.87],
  [-8.9, 42.3],
  [-9.1, 42.6],
  [-9.3, 43.0],
  [-9.2, 43.2],
  [-8.3, 43.55],
  [-7.9, 43.75],
  [-7.0, 43.55],
  [-5.8, 43.6],
  [-4.5, 43.4],
  [-3.8, 43.48],
  [-3.0, 43.35],
  [-2.0, 43.32],
  [-1.78, 43.38],
  [-1.4, 43.05],
  [-0.7, 42.85],
  [0.0, 42.7],
  [0.7, 42.85],
  [1.45, 42.6],
  [2.0, 42.4],
  [3.17, 42.43],
  [3.2, 42.2],
  [3.1, 41.85],
  [2.3, 41.4],
  [1.6, 41.2],
  [0.9, 41.0],
  [0.7, 40.7],
  [0.0, 40.0],
  [-0.3, 39.5],
  [0.2, 38.75],
  [-0.5, 38.3],
  [-0.75, 37.9],
  [-0.8, 37.6],
  [-1.3, 37.55],
  [-1.9, 36.95],
  [-2.2, 36.72],
  [-3.0, 36.75],
  [-4.4, 36.72],
  [-5.0, 36.45],
  [-5.6, 36.0],
  [-6.0, 36.2],
  [-6.35, 36.8],
  [-6.9, 37.2],
  [-7.4, 37.18],
  [-7.5, 37.6],
  [-7.1, 38.0],
  [-7.3, 38.45],
  [-7.0, 38.9],
  [-7.3, 39.4],
  [-7.5, 39.65],
  [-6.9, 40.25],
  [-6.85, 41.0],
  [-6.2, 41.6],
  [-6.6, 41.95],
  [-7.2, 41.88],
  [-8.1, 41.82],
];

const BALEARES: LL[][] = [
  [
    [2.35, 39.6],
    [2.75, 39.9],
    [3.1, 39.95],
    [3.45, 39.7],
    [3.25, 39.35],
    [2.95, 39.37],
    [2.7, 39.5],
  ],
  [
    [3.8, 40.05],
    [4.3, 39.95],
    [4.25, 39.82],
    [3.85, 39.92],
  ],
  [
    [1.2, 38.98],
    [1.6, 39.1],
    [1.6, 38.88],
    [1.3, 38.85],
  ],
];

const CANARIAS: LL[][] = [
  [
    [-16.92, 28.36],
    [-16.4, 28.55],
    [-16.12, 28.57],
    [-16.4, 28.3],
    [-16.65, 28.0],
    [-16.9, 28.1],
  ],
  [
    [-15.82, 28.0],
    [-15.6, 28.17],
    [-15.38, 28.05],
    [-15.45, 27.8],
    [-15.6, 27.74],
    [-15.8, 27.85],
  ],
  [
    [-14.5, 28.07],
    [-14.0, 28.4],
    [-13.85, 28.7],
    [-14.05, 28.6],
    [-14.3, 28.25],
  ],
  [
    [-13.85, 28.85],
    [-13.45, 29.2],
    [-13.45, 28.95],
    [-13.8, 28.85],
  ],
  [
    [-17.95, 28.85],
    [-17.75, 28.85],
    [-17.75, 28.5],
    [-17.85, 28.48],
  ],
  [
    [-17.35, 28.2],
    [-17.1, 28.15],
    [-17.2, 28.02],
    [-17.33, 28.08],
  ],
  [
    [-18.15, 27.78],
    [-17.9, 27.82],
    [-17.95, 27.65],
  ],
];

export const VIEW_W = 680;
export const VIEW_H = 520;
const K = 60;
const COS = Math.cos((40 * Math.PI) / 180);
const LON0 = -9.9;
const LAT0 = 44.3;

/** Recuadro de Canarias (en unidades del viewBox). */
export const CANARY_BOX = { x: 18, y: 418, w: 172, h: 84 };
const CK = 32;

export function project([lon, lat]: LL): [number, number] {
  if (lat < 30.5) {
    return [CANARY_BOX.x + 8 + (lon + 18.3) * COS * CK, CANARY_BOX.y + 12 + (29.5 - lat) * CK];
  }
  return [(lon - LON0) * COS * K, (LAT0 - lat) * K];
}

const r1 = (n: number) => Math.round(n * 10) / 10;
const path = (pts: LL[]) => pts.map((p, i) => `${i ? "L" : "M"}${project(p).map(r1).join(" ")}`).join("") + "Z";

export const LAND_PATHS: string[] = [PENINSULA, ...BALEARES, ...CANARIAS].map(path);

/** Retícula de meridianos y paralelos cada 2°, solo sobre la península. */
export const GRATICULE: { d: string; label: string; at: [number, number] }[] = [
  ...[-8, -6, -4, -2, 0, 2, 4].map((lon) => {
    const [x0, y0] = project([lon, 44]);
    const [, y1] = project([lon, 35.6]);
    return {
      d: `M${r1(x0)} ${r1(y0)}V${r1(y1)}`,
      label: `${Math.abs(lon)}°${lon < 0 ? "O" : lon > 0 ? "E" : ""}`,
      at: [x0, y0 - 4] as [number, number],
    };
  }),
  ...[36, 38, 40, 42, 44].map((lat) => {
    const [x0, y] = project([-9.8, lat]);
    const [x1] = project([4.6, lat]);
    return { d: `M${r1(x0)} ${r1(y)}H${r1(x1)}`, label: `${lat}°N`, at: [x1 + 4, y + 3] as [number, number] };
  }),
];

/** Hash determinista pequeño (para curvar cada hifa siempre igual). */
export function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967295;
}

/** Hifa: curva cuadrática con una ligera desviación perpendicular. */
export function hypha(a: [number, number], b: [number, number], seed: string): string {
  const [x1, y1] = a;
  const [x2, y2] = b;
  const dx = x2 - x1;
  const dy = y2 - y1;
  const bend = (hash(seed) - 0.5) * 0.6 + 0.18;
  const cx = (x1 + x2) / 2 - dy * bend;
  const cy = (y1 + y2) / 2 + dx * bend;
  return `M${r1(x1)} ${r1(y1)}Q${r1(cx)} ${r1(cy)} ${r1(x2)} ${r1(y2)}`;
}
