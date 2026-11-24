---
name: Herbario
product: InvestigaES — orientador de investigación universitaria
version: 2.0 (edición cianotipia, SCRUM-139)
status: vigente
updated: 2026-11-24
owner: SCRUM-96
stack: Next.js 15 · Tailwind CSS v4 (@theme) · framer-motion 12
source_of_truth:
  tokens: frontend/src/app/globals.css
  components: frontend/src/components/ui/index.ts
  live_catalog: /design
---

# Herbario — design system de InvestigaES

## 1. Visión

InvestigaES es **el herbario de la investigación española**. Cada grupo de investigación es un
**espécimen catalogado**: tiene una lámina (Plate), una ilustración a tinta generada con sus
datos (Specimen) y una etiqueta de herbario con su procedencia (HerbariumLabel).
El tono es el de un archivo científico editado por un estudio de diseño: sobrio, exacto,
con detalles obsesivos (marcas de registro, folios mono, cintas de montaje, regla de escala).

**Edición cianotipia (v2).** La paleta se inspira en las cianotipias botánicas de Anna Atkins (1843),
el primer libro ilustrado con fotografía: láminas de **azul de Prusia** sobre papel. El azul es la marca y la
tinta de los datos; el **minio** —el naranja de las rúbricas de los manuscritos— marca lo que hay que hacer
y la palabra que importa. Nada de violetas, degradados ni brillos.

## 2. Principios

1. **Papel y tinta primero.** Todo es papel cálido y tinta negro-azulada; el color es la excepción.
2. **Azul que informa, naranja que llama.** `prussian` es la marca (enlaces, foco, pestañas, datos); `minium` solo para la acción principal (una por vista) y el énfasis de un titular.
3. **La profundidad es un filete, no una sombra.** Bordes de 1 px, cero blur, cero glow, cero degradados decorativos.
4. **Cada dato cita su fuente.** Toda ficha muestra fuente oficial y fecha de recolección (`retrieved_at`).
5. **Retícula visible.** Secciones numeradas (`§ 01`), filetes a tinta, índice a la izquierda.
6. **Movimiento con propósito.** Se dibuja al entrar; responde rápido; respeta `prefers-reduced-motion`.

## 3. Color

Los tokens viven en `:root` / `:root[data-theme="dark"]` y se exponen como utilidades Tailwind
(`bg-paper`, `text-ink-muted`, `border-rule`, `bg-prussian`…). **No uses hex sueltos ni la
paleta por defecto de Tailwind** (`slate-*`, `white`, `teal-*`…).

| Token | Claro (día) | Oscuro (lámpara) | Uso | Contraste vs `paper` (claro · oscuro) |
|---|---|---|---|---|
| `paper` | `#F4F1EA` | `#10151D` | Fondo de página | — |
| `paper-deep` | `#EAE5DA` | `#171E28` | Lámina, superficies | — |
| `paper-edge` | `#DCD5C6` | `#232C38` | Cintas, sombra de etiqueta, skeleton | decorativo |
| `ink` | `#161B26` | `#E8E4DA` | Texto, trazo | 15.3 · 14.4 |
| `ink-muted` | `#454C5A` | `#B8BCC4` | Texto secundario | 7.6 · 9.6 |
| `ink-subtle` | `#5F6674` | `#8F95A0` | Folios, metadatos | 5.1 · 6.1 (4.6 · 5.6 sobre `paper-deep`) |
| `rule` | `#CDC6B6` | `#2A3442` | Filetes y bordes no esenciales | decorativo |
| `prussian` | `#1D4E89` | `#7FA8DB` | **Marca**: enlace, foco, pestaña activa, serie principal de datos | 7.4 · 7.4 |
| `prussian-ink` | `#163C6B` | `#A3C1E6` | Hover/pressed del azul, texto sobre `prussian-wash` | 9.8 · 9.9 |
| `prussian-wash` | `#DCE3EC` | `#1A2738` | Fondo de Tag azul, selección suave | — |
| `minium` | `#A63D0B` | `#F08A4B` | **Acento cálido**: botón primario (CTA), `<em>` del titular, subrayado de búsqueda | 5.7 · 7.4 |
| `minium-ink` | `#8A3209` | `#F6A877` | Hover/pressed del CTA | 7.3 · 9.4 |
| `minium-wash` | `#F6E2D3` | `#3A2416` | Fondo cálido puntual | — (`minium` encima: 5.1 · 5.8) |
| `oxide` | `#A12C2B` | `#F0877F` | Avisos, errores (carmín, distinto del minio) | 6.4 · 7.4 |
| `oxide-wash` | `#F2DAD6` | `#3A1D1C` | Fondo de aviso | — |
| `ochre` | `#7D5E14` | `#D4A94E` | Solo especímenes / gráficos | 5.3 · 8.4 |

- Texto sobre `minium` y sobre `prussian` → `text-paper` (5.7 / 7.4:1 claro, 7.4 / 7.4:1 oscuro). Todos los pares de texto cumplen **WCAG AA** (≥ 4.5:1).
- **Modo lámpara** (`data-theme="dark"` en `<html>`): cianotipo nocturno, azul tinta profundo (`#10151D`), nunca negro puro. Se fija antes del primer pintado con `THEME_INIT_SCRIPT`; se cambia con `<ThemeToggle/>` (persistido en `localStorage["gpr-theme"]`, clave interna). Variante Tailwind: `dark:`.
- **Grano de papel**: `body::before` con ruido SVG (`--grain-opacity` 0.07 / 0.10). No añadas otras texturas.
- Alias heredados (`brand`, `surface`, `line`, `muted`, `subtle`, `white`→`paper`) existen solo para que las páginas del MVP sigan funcionando. **No los uses en código nuevo.**

## 4. Tipografía

| Rol | Familia | Variable CSS / utilidad | Uso |
|---|---|---|---|
| Display (editor) | **Fraunces** (variable: `opsz`, `SOFT`, `WONK`) | `font-display` | Titulares, nombres de grupo en etiquetas (itálica) |
| Texto (redactor) | **Hanken Grotesk** | `font-sans` (por defecto) | Párrafos, UI, botones |
| Mono (máquina de escribir) | **IBM Plex Mono** 400/500 | `font-mono`, `.folio`, `.tabular` | Cifras, códigos de catálogo, fechas, folios |

Escala:
- `text-display-xl` clamp(56 → 152 px), lh 0.88, `font-light`, tracking −0.035em, `[font-variation-settings:'opsz'_144,'SOFT'_50]` — solo portadas (1 por página).
- `text-display` clamp(48 → 96 px), lh 0.94 — titulares de página.
- `text-display-sm` clamp(36 → 56 px), lh 1 — títulos de `Section`.
- Cuerpo `text-lg` (18 px) en introducciones, `text-base` (16 px) mínimo para texto corrido; medida máx. **60–68ch**.
- `.folio`: 11 px, mono, mayúsculas, tracking 0.08em, color `ink-subtle`. Para kickers, leyendas y metadatos.
- **Cifras siempre en mono tabular** (`<Stat/>` o `tabular font-mono`). Nunca en serif.
- Énfasis en titulares: `<em>` itálica de Fraunces, opcionalmente en `text-minium` (máx. una vez por titular).

## 5. Retícula y espaciado

- Contenedor: `mx-auto max-w-[88rem] px-4 sm:px-8` (16 px de medianil lateral en móvil).
- **12 columnas, medianil 24 px** (`gap-6`). Patrón de sección: índice en `lg:col-span-3`, contenido en `lg:col-span-9`.
- La retícula se puede **mostrar**: clase `.grid-lines` (filetes verticales tenues) en portadas.
- Escala de espaciado (px): 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 · 96. Entre secciones: `pb-20 sm:pb-28`.
- Secciones separadas por **filete a tinta** (`border-t border-ink`), numeradas `§ 01`, `§ 02`…
- Radios: `--radius-plate` = 2 px. Solo píldoras (`rounded-full`) en ThemeToggle y botón circular del buscador.

## 6. Componentes (`@/components/ui`)

| Componente | Cuándo | Notas |
|---|---|---|
| `Button` / `ButtonLink` | `variant="primary"` (minio, una por vista), `"ink"` (contorno), `"quiet"` (enlace con filete). `size` sm/md/lg, `arrow` añade flecha que avanza 4 px en hover. | Nunca sombras ni degradados. |
| `Plate` (alias `Card`) | Contenedor de cualquier ficha. `folio` = leyenda mono superior; `interactive` = sube 2 px y el borde pasa a tinta. | Lleva marcas de registro en las esquinas. |
| `Tag` (alias `Badge`) | ODS, áreas, estados. Tonos `outline` (por defecto), `prussian`, `ink`, `oxide` (avisos). | Mono mayúsculas, 24 px alto. |
| `Tabs` | Secciones de una ficha. ARIA completa, flechas/Inicio/Fin. Indicador = filete azul de Prusia deslizante. | `count` opcional en mono. |
| `Germinating` / `GerminatingPlate` (alias `Skeleton`) | Cargas. Pulso lento 2.4 s, brote a tinta. | `role="status"` en la lámina. |
| `Stat` + `StatRow` | KPIs. `size="lg"` en portadas. | Formato `es-ES` (1.284). |
| `Section` | Toda sección de página: `number`, `kicker`, `title`, `intro`. | El `h2` usa Fraunces light. |
| `PhraseSearch` | Búsqueda principal: «Quiero investigar sobre ___». Usa `onSubmit` o `action` (GET `?q=`). | Input en serif itálica azul de Prusia; subrayado de minio crece al enfocar. |
| `ThemeToggle` | En el header, a la derecha. | «Día» / «Lámpara», `aria-pressed`. |
| `Specimen` / `SpecimenLoupe` | Ilustración del grupo (ver §7). Loupe = lupa ×2.4 solo con ratón. | `annotated` añade FIG., escala y recuento. |
| `HerbariumLabel` | Siempre junto a un espécimen o en la cabecera de la ficha de grupo. | Campos: código, nombre, universidad, área, recolección (`retrieved_at`), fuente (enlace). |
| `Reveal` / `RevealItem` | Entrada escalonada de listas y rejillas. | `as="ul"`/`"li"` para semántica. |
| `catalogCode(uni, area, id)` | Código `UPV·IA·0042` (univ. · iniciales del área · nº a 4 cifras). | Usa el id numérico del grupo si existe. |

Foco de teclado: `outline 1.5px prussian` + `offset 3px` + halo de papel de 6 px. Nunca `outline: none` sin sustituto.

## 7. Specimen — reglas de mapeo datos → forma

Geometría pura en `specimen-geometry.ts` (`buildSpecimen`). PRNG mulberry32 sembrado con **FNV-1a del `id` del grupo** → mismo grupo, mismo dibujo, en servidor y cliente. ViewBox 240×340, suelo en y=252.

| Dato | Forma | Regla |
|---|---|---|
| `lines` (líneas de investigación) | **Hojas** alternas lanceoladas con nervio central y 3–5 nervios | `clamp(round(lines), 1, 12)`; menores hacia el ápice |
| `active === true` | **En flor** en el ápice | pétalos = `5 + (hojas mod 4)` (5–8), estambres, centro a tinta |
| `active === false` | **En reposo**: botón cerrado con dos sépalos | — |
| `researchers` | **Raíces** con raicillas | `clamp(round(√researchers × 1.6), 2, 13)` |
| `publications` | **Anillos/nudos** del tallo (doble trazo corto) | `clamp(ceil(log₂(pubs + 1)), 0, 11)` |
| `sdg` (ODS dominante) | **Familia de color** del lavado (fill 16 % hojas, 30 % pétalos) | prussian (azul): 6, 7, 13, 14, 15 · cobalt (azul gris): 2, 11, 12, 17 · ochre: 4, 8, 9 · oxide (minio): 1, 3, 5, 10, 16 · sin ODS → prussian |
| `id` | Semilla de todo lo aleatorio (inclinación, longitudes, cintas) | — |

- Trazo siempre `var(--ink)` (1.25 tallo, 0.9 hojas, 0.45 nervios). El color solo como **lavado translúcido**, nunca contorno.
- Detalles fijos: suelo punteado, dos cintas de montaje (`paper-edge`), en `annotated`: «FIG. n», regla 0–1 cm, recuento `7H · 12R · 9A`.
- Accesibilidad: `role="img"` con `aria-label` generado por `describeSpecimen()`.
- Composición recomendada: espécimen dentro de un fondo `paper-deep` y `HerbariumLabel` solapando la esquina inferior derecha (ver /design §05).

## 8. Movimiento

- **Dibujado** (Specimen): `pathLength` 0→1; suelo → raíces → tallo (0.55 s) → anillos → hojas (escalonadas) → flor → cintas. ≈ 2.6 s, una sola vez (`whileInView`, `once`).
- **Entrada** (`Reveal`): y 14 px → 0 + opacidad, 600 ms, stagger 70 ms, `--ease-leaf` = `cubic-bezier(.22,1,.36,1)`.
- **Respuesta** (hover/foco): 200 ms, `--ease-ink` = `cubic-bezier(.65,0,.35,1)`. Cambia color o filete; puede desplazar ≤ 4 px. **Nunca** escala, brillo, rebote ni parallax.
- **Lupa**: sigue al puntero sin inercia; solo `pointerType === "mouse"`.
- `prefers-reduced-motion: reduce` → sin dibujado ni stagger (estado final directo); transiciones CSS a 0.01 ms.

## 9. Imágenes

- **Sin fotos de stock.** La ilustración de un grupo es su `Specimen`.
- Fotos de universidades (si se usan, `lib/images.ts`): en `Plate`, con `grayscale` + `mix-blend-multiply` sobre `paper-deep` y crédito en `.folio`. Nunca a sangre ni con overlays de color.
- Iconos: trazo 1.2–1.25 px, `currentColor`, sin rellenos. Sin librerías de iconos coloridas ni emojis.
- Gráficos de datos: tinta + `prussian`; serie de contraste en minio (`#D0601F`), tercera `ochre`, alerta `oxide`. Teselas de mapa en gris neutro. Ejes en mono 11 px.

## 10. Do / Don't

| ✅ Do | ❌ Don't |
|---|---|
| `<Section number={2} kicker="Grupos" title="Quién investiga qué" />` | `<h2 className="text-3xl font-bold text-slate-900">` |
| `<Button arrow>Buscar grupos</Button>` (una por vista) | Tres botones naranjas en la misma fila |
| `<Stat value={1284} label="Grupos" />` | `<p className="text-4xl font-display">1284</p>` (cifra en serif) |
| `<Tag tone="oxide">Dato no verificado</Tag>` | `bg-red-500 text-white` para errores |
| `border border-rule` para separar | `shadow-lg`, `shadow-[0_0_40px_…]`, `blur`, `backdrop-blur` decorativo |
| Fondo `bg-paper` / `bg-paper-deep` | `bg-white`, `bg-gradient-to-*`, `from-violet-*`, glows |
| Titular: `font-display font-light` con `<em>` en una palabra | Titular en negrita sans, todo mayúsculas |
| `HerbariumLabel` con `sourceUrl` y `retrievedAt` reales | Ficha sin fuente ni fecha |
| `Specimen` con datos reales del grupo | Ilustraciones decorativas sin datos, fotos de laboratorio de stock |
| Texto ≤ 68ch, ≥ 16 px | Párrafos a ancho completo de 13 px |

## 11. Checklist para nuevas páginas

1. Importa todo desde `@/components/ui`. 2. Solo tokens de §3. 3. Una portada con `text-display(-xl)` máx.
4. Secciones con `<Section number>`. 5. Cifras en `<Stat>`. 6. Toda ficha con `HerbariumLabel`.
7. Revisa claro **y** lámpara, móvil 360 px, navegación con teclado y `prefers-reduced-motion`.
