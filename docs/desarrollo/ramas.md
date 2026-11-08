# Estrategia de ramas y entornos (SCRUM-68)

| Rama | Entorno | Despliegue | Quién escribe |
|---|---|---|---|
| `main` | **Prod** | Al final de cada sprint (release) | Solo mediante PR desde `develop` |
| `develop` | **Dev** | Automático en cada merge | Mediante PR desde `feature/*` |
| `feature/SCRUM-<n>-<descripcion>` | Local | — | Cada persona |

Reglas:

1. Nunca se hace commit directo a `main` ni a `develop`: siempre por pull request.
2. Las ramas de trabajo salen de `develop` y se llaman `feature/SCRUM-<n>-<slug>` (p.ej. `feature/SCRUM-41-busqueda-lexica`). Para arreglos urgentes en Prod: `hotfix/<slug>` desde `main`, con merge a `main` y a `develop`.
3. Un PR necesita la **CI en verde** (ruff + pytest + build del frontend) y una revisión de otra persona del equipo.
4. Los PR de `feature/*` se fusionan con *squash merge*, y el título del PR empieza por la clave de Jira: `SCRUM-41: búsqueda léxica multicampo`.
5. **Release (fin de sprint):** PR `develop → main` con la lista de tickets del sprint, fusionado con *merge commit* (no *squash*) y etiqueta `vX.Y-<nombre>` (p.ej. `v0.1-sprint1`). Checklist completo en [release.md](release.md) (SCRUM-74).
6. La base de datos es **compartida entre Dev y Prod** (decisión D-05). Los cambios de esquema deben ser aditivos e idempotentes (`db/*.sql`), y se aplican con `make db-schema` antes de desplegar el código que los usa.

Protección de ramas en GitHub (Settings → Branches): `main` y `develop` requieren PR, la CI en verde y 1 aprobación.
