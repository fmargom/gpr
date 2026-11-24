---
name: InvestigaES corporativo
product: InvestigaES — orientador de investigación universitaria
version: 3.0 (SCRUM-141, sustituye a «Herbario»)
status: vigente
updated: 2026-11-24
stack: Next.js 15 · Tailwind CSS v4 (@theme) · lucide-react · Leaflet
source_of_truth:
  tokens: frontend/src/app/globals.css
  components: frontend/src/components/ui/index.ts
---

# InvestigaES — design system

## 1. Visión

Producto de software sobrio, al estilo de los asistentes y herramientas actuales (ChatGPT, Claude, Linear).
**El asistente es la pieza central** (portada = chat). El resto de vistas sirven para que el usuario sepa
siempre qué datos tiene delante: universidades, grupos, oportunidades y su fuente oficial.

Nada de metáforas decorativas (herbario, especímenes, láminas, papel, grano, serif editorial).

## 2. Principios

1. **Claridad antes que estilo.** Títulos cortos y literales («Explorar grupos», «Cifras clave»).
2. **Neutros + un acento.** Fondo blanco (o casi negro en oscuro), texto casi negro, un único azul de acento.
3. **El botón principal es negro** (blanco en oscuro). Una acción principal por vista.
4. **Cada dato cita su fuente.** Fichas con fuente oficial y fecha de actualización; «—» = dato no disponible, nunca 0.
5. **Logos de universidad** como identificador visual (componente `UniversityLogo`; si no hay logo libre, sigla).
6. **Accesible** (WCAG AA), responsive desde móvil, respeta `prefers-reduced-motion`.

## 3. Color (tokens en `globals.css`)

Los nombres heredados se mantienen; su valor es corporativo. No uses hex sueltos ni la paleta por defecto de Tailwind.

| Token | Claro | Oscuro | Uso |
|---|---|---|---|
| `paper` | `#FFFFFF` | `#0F0F11` | Fondo |
| `paper-deep` | `#F7F7F8` | `#17171A` | Barra lateral, superficies secundarias, hover |
| `paper-edge` | `#ECECEE` | `#26262B` | Skeleton, elementos activos |
| `ink` / `ink-muted` / `ink-subtle` | `#0E0E10` / `#4B4B55` / `#6B6B76` | `#F4F4F5` / `#B4B4BC` / `#8E8E98` | Texto |
| `rule` / `rule-strong` | `#E6E6EA` / `#D4D4DA` | `#26262B` / `#3A3A41` | Bordes |
| `prussian` (acento) | `#2B59C3` | `#7C9CF5` | Enlaces, foco, datos, pestaña activa |
| `minium` (CTA) | `#0E0E10` | `#F4F4F5` | Botón principal |
| `oxide` | `#C2362F` | `#F2857E` | Errores y avisos |

## 4. Tipografía

Una sola familia: **Geist** (interfaz) y **Geist Mono** solo para identificadores o código.
Títulos de página `text-3xl/4xl font-semibold tracking-tight`; secciones `text-2xl font-semibold`; cuerpo `text-[0.9375rem]`.
Sin cursivas ni pesos finos en titulares.

## 5. Componentes (`frontend/src/components/ui/`)

- `Button` / `ButtonLink`: `primary` (negro), `ink` (secundario con borde), `quiet` (enlace azul).
- `Plate` (= Card): borde fino, radio 12 px, sombra mínima.
- `Tag` (= Badge), `Tabs`, `Stat`/`StatRow` (tarjetas de cifra), `Section`, `Skeleton`, `ThemeToggle`.
- `HerbariumLabel`: ficha de procedencia (universidad, área, actualización, fuente). Nombre heredado.
- Fuera de `ui/`: `UniversityLogo`, `RecommendationCard`, `Chat`, barra lateral (`Header`), mapa (`map/ResearchMap`).
- Iconos: lucide-react a `size-4`/`size-5`.

## 6. Estructura de la aplicación

- **Barra lateral** (escritorio fija y plegable; móvil en panel): nueva conversación, navegación, historial local de conversaciones y tema.
- **Portada = asistente**: pregunta grande, ejemplos y cifras de cobertura; hilo centrado (máx. 48 rem) con compositor fijo abajo.
- **Explorar**, **Universidades**, **Comparar**, **Mapa** (búsqueda por área/tema sobre Leaflet con teselas OSM en gris), **Informe** (imprimible).

## 7. Movimiento

Transiciones cortas (150–250 ms) en hover, foco y apertura de paneles. Nada de animaciones decorativas.
