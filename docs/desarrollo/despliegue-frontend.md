# Despliegue del frontend en Vercel (SCRUM-73)

Un único proyecto Vercel (`gpr`, team `ordantis-8590s-projects`) conectado al repositorio de GitHub:

- **Prod:** https://gpr-plum.vercel.app
- **Dev** (alias fijo de la rama `develop`): https://gpr-git-develop-ordantis-8590s-projects.vercel.app

| Entorno | Rama | Tipo en Vercel | Backend (`NEXT_PUBLIC_API_URL`) | Supabase |
|---|---|---|---|---|
| **Prod** | `main` | Production | servicio Render Prod | proyecto compartido |
| **Dev** | `develop` | Preview (rama `develop`) | servicio Render Dev | mismo proyecto (D-05) |

## Configuración del proyecto

1. Vercel → *Add New Project* → importar el repositorio de GitHub.
2. **Root Directory:** `frontend`. Framework: Next.js (se detecta solo). Build `npm run build`, Node 20.
3. *Settings → Git → Production Branch:* `main`.
4. *Settings → Environment Variables*:

   | Variable | Production | Preview (rama `develop`) |
   |---|---|---|
   | `NEXT_PUBLIC_SUPABASE_URL` | `https://<ref>.supabase.co` | igual |
   | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | clave publicable | igual |
   | `NEXT_PUBLIC_API_URL` | URL Render Prod | URL Render Dev |

   En Preview, limita `NEXT_PUBLIC_API_URL` a la rama `develop` (*Preview → Select branch*). Así Dev usa siempre
   su backend. Opcional: *Domains* → asignar un dominio fijo (p. ej. `gpr-dev.vercel.app`) a la rama `develop`.
5. Las variables `NEXT_PUBLIC_*` se incrustan en el build: si cambian, hay que **volver a desplegar**.

## CORS en el backend

Cada servicio de Render debe permitir el dominio de su frontend en `CORS_ORIGINS` (SCRUM-57):

- Render Prod: `CORS_ORIGINS=https://gpr-plum.vercel.app`
- Render Dev: `CORS_ORIGINS=https://gpr-git-develop-ordantis-8590s-projects.vercel.app,http://localhost:3000`

Supabase no necesita CORS: la clave publicable funciona desde cualquier origen y RLS solo permite lectura.

## Comprobación tras desplegar (en Dev y luego en Prod)

1. `/` carga y un chip lleva a `/explorar?q=…` con resultados.
2. Un filtro (universidad, ciudad o tipo) cambia los resultados.
3. «Ver detalle» abre `/grupos/<id>` con líneas e investigadores, y «Ficha oficial» abre la fuente.
4. Con el chat (SCRUM-63): `/chat` → tarjeta → detalle.
5. Probar en el móvil.

Si la primera búsqueda tarda, es el arranque en frío de Render (R-11): el explorador lo avisa a los 4 s.
