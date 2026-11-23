# Fuentes de datos del MVP — resumen

Análisis realizado el 2026-11-07 (SCRUM-22, 23, 25 · épica SCRUM-6).

| | UPV | UV | UC3M |
|---|---|---|---|
| Ficha | [upv-explora.md](upv-explora.md) | [uv-oct.md](uv-oct.md) | [uc3m-research-portal.md](uc3m-research-portal.md) |
| robots.txt | ✅ Permitido | ✅ Permitido | ✅ `/display` · ⛔ `/dataservice`, `/individual*` |
| Método | HTML estático | HTML estático | HTML estático |
| Unidad "grupo" | Estructura (instituto/depto./centro) | Grupo | Grupo |
| Grupo | ⚠️ Estructura | ✅ | ✅ |
| Descripción | ❌ | ✅ | ❌ |
| Líneas | ✅ (+ descripción) | ✅ (+ descripción) | ✅ (solo título) |
| Investigadores | ⚠️ Solo recuento | ✅ (+ rol) | ✅ (+ director) |
| URL oficial | ✅ | ✅ | ✅ |
| Idioma | ES (VA/EN disponibles) | **CA**/ES/EN mezclado | EN (VIVO) / ES |
| Grupos | 79 estructuras | 451 | 136 |
| Líneas | 1.167 | ~1.000–1.400 (est.) | ~500–800 (est.) |

## Conclusiones para el modelo de datos

1. **El nivel de grano no es homogéneo.** UPV no expone grupos, sino estructuras. Se resuelve con `research_group.group_type` (D-11).
2. **Descripción e investigadores no pueden ser obligatorios** (UPV, UC3M). Ver la política de nulos en [../modelo-datos/modelo-datos.md](../modelo-datos/modelo-datos.md).
3. **Contenido multilingüe** (CA/ES/EN): se usa `language` por registro, búsqueda léxica con la configuración `simple` + `unaccent`, y un único modelo de embeddings multilingüe (D-12).
4. **No guardar emails** aunque la fuente los publique (UV) (D-13).

Oportunidades (tabla `opportunity`): AEI y BDNS, ver [aei-bdns.md](aei-bdns.md) (SCRUM-107).

## Trabajo futuro: ofertas de TFG/TFM (SCRUM-129)

El modelo ya admite oportunidades `tfg`, `tfm` y `hosting_offer`, y hoy se detectan por texto en las convocatorias
de AEI/BDNS (p.ej. becas para TFG/TFM). No se ha añadido ningún conector nuevo. Candidatos a revisar en una
iteración posterior (comprobando antes `robots.txt` y términos de uso de cada portal):

- Portales de ofertas de TFG/TFM de las universidades ya conectadas (UPV, UV, UC3M, UGR, UPM, UA…), que suelen
  publicarse por escuela/facultad y a menudo tras autenticación de estudiante (en ese caso, descartados).
- Ofertas de acogida de grupos (p.ej. «expression of interest» de MSCA en EURAXESS), que encajarían como
  `hosting_offer` reutilizando el conector de EURAXESS.

Jerarquía de unidades organizativas (facultades, departamentos, institutos) desde organigramas oficiales: ver [organigramas.md](organigramas.md) (SCRUM-137).
