# Lecturas de datos con la API REST de Supabase (SCRUM-58)

Las lecturas (universidades, grupos, detalle de grupo y líneas) **no pasan por FastAPI**: el frontend las hace directamente con `supabase-js` y la **clave publicable**. FastAPI solo expone la lógica propia: `/search`, `/recommend` y `/chat` (ver [api-backend.md](api-backend.md)).

## Seguridad (`db/rls.sql`)

| | `anon` / `authenticated` (frontend) | `postgres` (backend y scripts, vía `DATABASE_URL`) |
|---|---|---|
| Lectura de tablas MVP | ✅ RLS con política `SELECT` `using (true)` | ✅ |
| Columnas `embedding`, `search_tsv` | ❌ (sin permiso de columna) | ✅ |
| INSERT / UPDATE / DELETE | ❌ (sin políticas ni permisos) | ✅ (`pipeline/load.py`) |
| Funciones `search_lexical` / `search_concepts` / `search_semantic` (RPC) | ❌ | ✅ (FastAPI) |

- La clave `service_role` **no se usa en ningún sitio**: ni en el frontend ni en el repositorio. Backend y scripts usan `DATABASE_URL`, que solo vive en variables de entorno (Render) o en `.env` local, que no se versiona.
- Comprobado en `tests/test_pipeline_db.py::test_anon_role_is_read_only_and_hides_embeddings`.

> ⚠️ Por los permisos de columna, **no se puede usar `select('*')`** en `research_group` ni en `research_line`: siempre hay que listar las columnas.

## Consultas de referencia (`supabase-js` v2)

```ts
import { createClient } from "@supabase/supabase-js";
import type { Database } from "@/types/supabase";

const supabase = createClient<Database>(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
);

// Universidades (filtros de la UI)
const { data: universities } = await supabase
  .from("university")
  .select("id, code, name, city, ror_id")
  .order("name");

// Listado paginado de grupos de una universidad (20 por página)
const page = 0;
const { data: groups, count } = await supabase
  .from("research_group")
  .select("id, name, acronym, group_type, area, university!inner(code, name, city)", { count: "exact" })
  .eq("university.code", "UV")
  .order("name")
  .range(page * 20, page * 20 + 19);

// Detalle de grupo en UNA consulta: universidad + líneas + investigadores (a través de la tabla N:M)
const { data: group } = await supabase
  .from("research_group")
  .select(`
    id, name, acronym, group_type, description, area, website, official_url, retrieved_at,
    university ( code, name, city ),
    research_line ( id, name, description, category, language ),
    group_researcher ( role, researcher ( id, full_name, position, profile_url ) )
  `)
  .eq("id", groupId)
  .single();

// Líneas de investigación (paginado)
const { data: lines } = await supabase
  .from("research_line")
  .select("id, name, description, group_id, research_group ( name, university ( code ) )")
  .range(0, 49);
```

PostgREST deduce las relaciones a partir de las claves foráneas: `research_group → university`, `research_line → research_group` y `group_researcher → research_group / researcher`.

## Tipos TypeScript

`frontend/src/types/supabase.ts` se genera desde la base de datos real:

```bash
npx supabase gen types typescript --project-id <project-ref> --schema public > frontend/src/types/supabase.ts
```

Hay que regenerarlo cada vez que cambie `db/*.sql`.
