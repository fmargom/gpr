"""Vinculación proyecto CORDIS -> grupo de investigación (SCRUM-105).

CORDIS solo identifica a la *organización* (la universidad), nunca al grupo ni al investigador responsable, así
que no se puede casar por personas. El criterio es semántico y conservador (ver docs/fuentes/cordis.md):

1. Texto del proyecto: `título. objetivo` (el tokenizador corta a 512 tokens).
2. Texto del grupo: el mismo que usa la búsqueda (`pipeline.embed.group_text`: nombre, sigla, área,
   descripción y nombres de sus líneas).
3. Coseno entre ambos con el modelo de la búsqueda (multilingual-e5-small, prefijo `passage:` en los dos).
4. Solo se comparan grupos **de la universidad que participa** en el proyecto.
5. Corrección de *hubness*: a cada coseno se le resta el coseno medio de ese grupo con todos los proyectos de
   su universidad (`score` = coseno centrado). Sin ella, los grupos de texto genérico acaparan proyectos.
6. Se vincula **un solo** grupo, el mejor, si `coseno >= MIN_COSINE`, `score >= THRESHOLD` y supera al
   segundo por `MARGIN`. Si dos grupos casi empatan no se asigna ninguno: preferimos perder vínculos a
   inventarlos. El rol en group_project es 'unknown' (CORDIS da el rol de la universidad, no del grupo).

Precisión estimada a mano: ~73 % (22/30 vínculos aceptados correctos o plausibles, muestra aleatoria).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence

import numpy as np
from pydantic import BaseModel, ConfigDict

from .embed import group_text

THRESHOLD = 0.03  # coseno centrado mínimo (calibrado a mano sobre UPV/UV/UC3M, ver docs/fuentes/cordis.md)
MARGIN = 0.005  # ventaja mínima del primer grupo sobre el segundo (centrado)
MIN_COSINE = 0.82  # coseno bruto mínimo

EmbedFn = Callable[[list[str]], np.ndarray]


class GroupLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    university_code: str
    group_external_id: str
    source: str = "cordis"
    external_id: str
    role: str = "unknown"  # CORDIS da el rol de la universidad, no el del grupo
    score: float
    method: str = "semantic"
    source_url: str


def project_text(title: str, description: str | None) -> str:
    return f"{title}. {description}" if description else title


def group_texts(groups: Sequence[dict], lines: Sequence[dict]) -> dict[tuple[str, str], str]:
    """{(universidad, grupo): texto} a partir de groups.csv y lines.csv del dataset."""
    names: dict[tuple[str, str], list[str]] = defaultdict(list)
    for ln in lines:
        names[(ln["university_code"], ln["group_external_id"])].append(ln["name"])
    out = {}
    for g in groups:
        key = (g["university_code"], g["external_id"])
        out[key] = group_text(
            g["name"], g.get("acronym") or None, g.get("area") or None, g.get("description") or None, names[key]
        )
    return out


def link(
    participations: Sequence[dict],
    projects: dict[str, dict],
    groups: dict[tuple[str, str], str],
    embed: EmbedFn,
    *,
    threshold: float = THRESHOLD,
    margin: float = MARGIN,
    min_cosine: float = MIN_COSINE,
) -> tuple[list[GroupLink], list[dict]]:
    """Devuelve (vínculos aceptados, candidatos top-3 de cada participación para auditoría).

    `participations`: dicts con university_code, external_id y role. `projects`: {external_id: {title,
    description, source_url}}. `groups`: {(universidad, grupo): texto}. `embed`: textos -> matriz normalizada.
    """
    by_univ: dict[str, list[str]] = defaultdict(list)
    for u, g in groups:
        by_univ[u].append(g)
    univ_vecs: dict[str, np.ndarray] = {}
    for u, gids in by_univ.items():
        univ_vecs[u] = embed([groups[(u, g)] for g in gids])

    todo = [p for p in participations if p["university_code"] in univ_vecs and p["external_id"] in projects]
    ids = sorted({p["external_id"] for p in todo})
    vecs = embed([project_text(projects[i]["title"], projects[i].get("description")) for i in ids]) if ids else []
    pvec = dict(zip(ids, vecs, strict=True))

    links: list[GroupLink] = []
    audit: list[dict] = []
    by_project: dict[str, list[dict]] = defaultdict(list)
    for p in todo:
        by_project[p["university_code"]].append(p)
    for u, plist in by_project.items():
        raw = np.stack([pvec[p["external_id"]] for p in plist]) @ univ_vecs[u].T  # (proyectos, grupos)
        # Corrección de "hubness": cada grupo resta su coseno medio con todos los proyectos de su universidad,
        # para que los grupos de texto genérico no acaparen proyectos (con una sola fila no se corrige).
        adj = raw - raw.mean(axis=0, keepdims=True) if len(plist) > 1 else raw - raw.mean()
        for p, r, a in zip(plist, raw, adj, strict=True):
            pid = p["external_id"]
            order = np.argsort(-a)[:3]
            best, second = float(a[order[0]]), float(a[order[1]]) if len(order) > 1 else -1.0
            ok = float(r[order[0]]) >= min_cosine and best >= threshold and best - second >= margin
            for rank_i, j in enumerate(order, 1):
                audit.append({
                    "university_code": u, "external_id": pid, "rank": rank_i, "group_external_id": by_univ[u][j],
                    "cosine": round(float(r[j]), 4), "score": round(float(a[j]), 4), "accepted": ok and rank_i == 1,
                })  # fmt: skip
            if ok:
                links.append(
                    GroupLink(
                        university_code=u,
                        group_external_id=by_univ[u][order[0]],
                        external_id=pid,
                        role="unknown",
                        score=round(best, 4),
                        source_url=projects[pid]["source_url"],
                    )  # fmt: skip
                )
    return links, audit
