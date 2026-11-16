# Frontend (Next.js)

Next.js 15 (App Router) + TypeScript + Tailwind CSS 4. Pantallas MVP según `docs/frontend/wireframes.md` (SCRUM-60).

| Ruta | Pantalla | Ticket | Datos |
|---|---|---|---|
| `/` | Inicio con buscador | SCRUM-62 | — |
| `/explorar` | Explorador con filtros y tipo de búsqueda (combinada, por significado, por palabras) | SCRUM-64, 45 | `GET {NEXT_PUBLIC_API_URL}/search?mode=…` (FastAPI) |
| `/grupos/[id]` | Detalle de grupo | SCRUM-65 | Supabase (`supabase-js`), una consulta con embebidos |
| `/chat` | Asistente: citas con fuente, sugerencias y botón «Ver sugerencia completa» | SCRUM-63, 85 | `POST /chat` |
| `/informe` | Informe narrativo con gráficas (afinidad, trade-off, mapa, ODS) | SCRUM-86..89 | `POST /report` |

## Estructura

```
src/
  app/            rutas (layout común con cabecera, páginas, 404 y errores)
  components/     Header, SearchBox, Explorer, ResultCard, Chat, RecommendationCard, CitedText, States
    report/       Report (vista del informe), AffinityChart, TradeoffChart, ReportMap (Leaflet), SdgList
  lib/
    api.ts        cliente tipado de FastAPI (/search)
    chat.ts       cliente de /chat y tipos de recomendación, perfil y fuentes
    report.ts     cliente de /report, contrato del informe y paso del perfil desde el chat (sessionStorage)
    supabase.ts   cliente supabase-js con la clave publicable (solo lectura, RLS)
    groups.ts     consulta del detalle de grupo
    labels.ts     universidades, tipos, textos
  types/
    supabase.ts   tipos de la BD (SCRUM-58). Regenerar con
                  npx supabase gen types typescript --project-id <ref> --schema public > src/types/supabase.ts
    domain.ts     valores de los CHECK (group_type, role) que gen types deja como string
```

## Variables de entorno

Son públicas (se incrustan en el bundle). En Vercel se configuran por entorno; para probar en tu máquina,
crea `frontend/.env.local` (no se versiona):

```
NEXT_PUBLIC_SUPABASE_URL=https://<project-ref>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<clave publicable>
NEXT_PUBLIC_API_URL=https://<backend>.onrender.com
```

La clave `service_role` no se usa nunca en el frontend. Con `select('*')` no se puede leer `research_group`
ni `research_line`, porque las columnas `embedding` y `search_tsv` están ocultas al rol `anon`; hay que listar
las columnas.

## Comandos

```bash
npm ci
npm run dev        # http://localhost:3000
npm run build      # lo ejecuta la CI
npm run lint
npm run typecheck
npm run format     # prettier (ancho 120)
```

El build no necesita las variables: las páginas que leen datos se renderizan bajo demanda.

Despliegue en Vercel (Dev y Prod): `docs/desarrollo/despliegue-frontend.md` (SCRUM-73).
