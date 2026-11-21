# Despliegue del backend en Render (SCRUM-72)

Dos servicios web definidos en [`render.yaml`](../../render.yaml) (Blueprint), con la imagen de
[`backend/Dockerfile`](../../backend/Dockerfile):

| Entorno | Servicio | Rama | `APP_ENV` | Base de datos | `CORS_ORIGINS` |
|---|---|---|---|---|---|
| **Dev** | `gpr-api-dev` | `develop` | `dev` | Supabase (proyecto compartido, D-05) | `https://gpr-git-develop-ordantis-8590s-projects.vercel.app,http://localhost:3000` |
| **Prod** | `gpr-api-prod` | `main` | `prod` | Supabase (el mismo) | `https://gpr-plum.vercel.app` |

Plan *free*, región Frankfurt (la más cercana a Supabase `eu-west-3`). Cada push a la rama redespliega
solo si cambian `backend/`, `pyproject.toml`, `uv.lock` o `render.yaml`.

## Crear los servicios (una vez)

1. Render → **New → Blueprint** → conectar GitHub y elegir `fmargom/gpr`. Render lee `render.yaml`.
2. Rellenar las variables marcadas `sync: false` (no se guardan en el repositorio):
   - `DATABASE_URL`: Supabase → *Connect* → **Session pooler**
     (`postgresql://postgres.<ref>:<contraseña>@aws-1-eu-west-3.pooler.supabase.com:5432/postgres`).
     Es la misma cadena que el `.env` local. Usar el pooler (IPv4), no la conexión directa (solo IPv6).
   - `CORS_ORIGINS`: la URL del frontend de ese entorno, sin barra final; varias, separadas por comas
     (valores en la tabla de arriba). Dev usa el alias fijo de la rama `develop` en Vercel, no las URLs por commit.
3. *Apply*. La primera build tarda unos minutos.
4. Copiar las URLs `https://gpr-api-dev.onrender.com` y `https://gpr-api-prod.onrender.com` (Render puede añadir un
   sufijo si el nombre está cogido) y ponerlas en Vercel como `NEXT_PUBLIC_API_URL`
   (ver [despliegue-frontend.md](despliegue-frontend.md)).

**Clave del LLM:** `GEMINI_API_KEY` (Google AI Studio), variable `sync: false` en los dos servicios. Sin ella,
`/chat` responde sin LLM (`/health` → `"llm": "not_configured"`). La clave `service_role` de Supabase **no** se usa.

## Comprobación (criterio de aceptación)

```bash
for env in dev prod; do
  curl -s https://gpr-api-$env.onrender.com/health          # {"status":"ok","env":"<env>","db":"ok"}
  curl -s "https://gpr-api-$env.onrender.com/search?q=agua&limit=1" | head -c 300; echo
done
```

- `/health` → `db: "ok"` prueba la conexión a Supabase; `/search` prueba una consulta real.
- CORS: `curl -s -o /dev/null -w "%{http_code}\n" -X OPTIONS -H "Origin: <url-frontend>" -H "Access-Control-Request-Method: GET" .../search` → `200`; con otro origen → `400`.
- Render usa `/health` como *health check*: si la BD falla, el servicio sigue respondiendo (`db: "error"`), así que
  revisar ese campo.

## Notas

- **Arranque en frío (R-11):** en el plan free el servicio se duerme tras ~15 min sin tráfico y tarda ~30–60 s en
  despertar. El frontend lo avisa a los 4 s.
- **Pool de conexiones:** `DB_POOL_MAX=3` por servicio para no agotar las conexiones del session pooler del plan
  free de Supabase.
- **Probar la imagen en local:**
  ```bash
  docker build -f backend/Dockerfile -t gpr-api .
  docker run --rm -p 8000:10000 -e PORT=10000 -e APP_ENV=dev --env-file .env gpr-api
  curl localhost:8000/health
  ```
  La imagen no incluye `.env` (`.dockerignore`) y corre con un usuario sin privilegios.
- **Embeddings (Sprint 2):** la imagen descarga el modelo de consultas (~125 MB) al construirse, así que la build
  necesita salida a `huggingface.co` y tarda algo más. El contenedor usa ~240 MB de los 512 MB del plan free
  (medido con `docker run --memory=512m`). `/health` informa en `embeddings` (`loading` durante los primeros
  segundos, luego `ready`). Con `EMBEDDINGS_ENABLED=false` el servicio funciona solo con la parte léxica.
- **Orden del despliegue:** el backend del Sprint 2 necesita las funciones `search_semantic_groups` y los
  embeddings en la base de datos. Aplicar antes `make db-schema` y `make data-enrich` (ver [release.md](release.md)).
