"""Clasificación de las líneas de investigación por ODS (SCRUM-92).

    DATABASE_URL=postgresql://... uv run python -m pipeline.sdg --apply      # escribe sdg y sdg_scores
    uv run python -m pipeline.sdg --evaluate                                 # precisión sobre la muestra etiquetada

Clasificación *zero-shot* por similitud de embeddings, con el mismo modelo que la búsqueda (D-22):

1. Cada ODS se describe con varios textos (título oficial y temas de sus metas, en castellano e inglés).
2. Similitud de una línea con un ODS = máximo coseno entre el embedding de la línea (el ya guardado por
   `pipeline.embed`) y los de los textos de ese ODS.
3. Como el modelo da cosenos comprimidos, la puntuación que se compara con el umbral es el **margen**: la
   similitud con ese ODS menos la media de la línea con los 17 ODS. Una línea genérica se parece un poco a todos
   y su margen es bajo.
4. Se asignan los ODS con margen ≥ `THRESHOLD` (como mucho `MAX_SDGS`, de mayor a menor). Si ninguno llega, la
   línea queda **sin ODS**: no se fuerza ninguna asignación.

`THRESHOLD` se ajustó con la muestra etiquetada a mano de `evaluation/sdg_sample.json` (50 líneas) para tener
precisión ≥ 0,7. Detalle en docs/evaluacion/ods.md.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import psycopg

from backend.app.embeddings import Embedder
from backend.app.sdg import SDG_NAMES

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "evaluation" / "sdg_sample.json"

THRESHOLD = 0.035
MAX_SDGS = 3

# Textos por ODS: título oficial + temas de sus metas (Agenda 2030, Naciones Unidas), en castellano e inglés.
SDG_TEXTS: dict[int, list[str]] = {
    1: [
        "Fin de la pobreza: erradicar la pobreza extrema, protección social, exclusión social y vulnerabilidad económica",
        "No poverty: ending extreme poverty, social protection systems, economic vulnerability and social exclusion",
    ],
    2: [
        "Hambre cero: seguridad alimentaria, nutrición, agricultura sostenible, producción de alimentos y cultivos",
        "Zero hunger: food security, improved nutrition, sustainable agriculture, crop and food production",
    ],
    3: [
        "Salud y bienestar: enfermedades, medicina, tratamientos, salud pública, salud mental, cáncer, atención sanitaria",
        "Good health and well-being: diseases, medicine, therapies, public health, mental health, cancer, healthcare",
    ],
    4: [
        "Educación de calidad: enseñanza y aprendizaje, formación del profesorado, didáctica, educación inclusiva",
        "Quality education: teaching and learning, teacher training, pedagogy, inclusive and equitable education",
    ],
    5: [
        "Igualdad de género: mujeres, feminismo, violencia de género, brecha de género, igualdad entre mujeres y hombres",
        "Gender equality: women, feminism, gender-based violence, gender gap, empowerment of women and girls",
    ],
    6: [
        "Agua limpia y saneamiento: gestión del agua, depuración de aguas residuales, recursos hídricos, calidad del agua",
        "Clean water and sanitation: water management, wastewater treatment, water resources, water quality",
    ],
    7: [
        "Energía asequible y no contaminante: energías renovables, solar, eólica, eficiencia energética, redes eléctricas",
        "Affordable and clean energy: renewable energy, solar, wind, energy efficiency, power grids, energy storage",
    ],
    8: [
        "Trabajo decente y crecimiento económico: empleo, mercado laboral, condiciones de trabajo, productividad",
        "Decent work and economic growth: employment, labour market, working conditions, productivity, entrepreneurship",
    ],
    9: [
        "Industria, innovación e infraestructura: procesos industriales, fabricación, infraestructuras, "
        "telecomunicaciones, transferencia tecnológica",
        "Industry, innovation and infrastructure: industrial processes, manufacturing, resilient infrastructure, "
        "telecommunications, technology transfer",
    ],
    10: [
        "Reducción de las desigualdades: desigualdad social y económica, migraciones, inclusión, discriminación, "
        "discapacidad",
        "Reduced inequalities: social and economic inequality, migration, inclusion, discrimination, disability",
    ],
    11: [
        "Ciudades y comunidades sostenibles: urbanismo, vivienda, movilidad urbana, transporte público, patrimonio "
        "cultural",
        "Sustainable cities and communities: urban planning, housing, urban mobility, public transport, "
        "cultural heritage",
    ],
    12: [
        "Producción y consumo responsables: economía circular, reciclaje, gestión de residuos, uso eficiente de "
        "recursos, consumo sostenible",
        "Responsible consumption and production: circular economy, recycling, waste management, resource efficiency",
    ],
    13: [
        "Acción por el clima: cambio climático, emisiones de gases de efecto invernadero, adaptación y mitigación, "
        "riesgos climáticos",
        "Climate action: climate change, greenhouse gas emissions, adaptation and mitigation, climate risks",
    ],
    14: [
        "Vida submarina: océanos, mares, ecosistemas marinos, pesca, acuicultura, contaminación marina",
        "Life below water: oceans, seas, marine ecosystems, fisheries, aquaculture, marine pollution",
    ],
    15: [
        "Vida de ecosistemas terrestres: biodiversidad, bosques, conservación de especies, suelos, desertificación, "
        "incendios forestales",
        "Life on land: biodiversity, forests, species conservation, soils, desertification, wildfires",
    ],
    16: [
        "Paz, justicia e instituciones sólidas: derecho, derechos humanos, justicia, corrupción, transparencia, "
        "instituciones públicas, democracia",
        "Peace, justice and strong institutions: law, human rights, justice, corruption, transparency, "
        "public institutions, democracy",
    ],
    17: [
        "Alianzas para lograr los objetivos: cooperación internacional al desarrollo, ayuda al desarrollo, "
        "alianzas globales",
        "Partnerships for the goals: international development cooperation, development aid, global partnerships",
    ],
}


def sdg_matrix(embedder: Embedder) -> tuple[np.ndarray, np.ndarray]:
    """Embeddings de los textos de los ODS y, para cada texto, su ODS."""
    owners = np.array([sdg for sdg, texts in SDG_TEXTS.items() for _ in texts])
    vectors = embedder.encode([t for texts in SDG_TEXTS.values() for t in texts], kind="query")
    return vectors, owners


def margins(line_vectors: np.ndarray, sdg_vectors: np.ndarray, owners: np.ndarray) -> np.ndarray:
    """Matriz líneas x 17 con el margen de cada ODS (similitud máxima menos la media de la línea)."""
    sims = line_vectors @ sdg_vectors.T
    per_sdg = np.stack([sims[:, owners == sdg].max(axis=1) for sdg in sorted(SDG_TEXTS)], axis=1)
    return per_sdg - per_sdg.mean(axis=1, keepdims=True)


def assign(margin_row: np.ndarray, threshold: float = THRESHOLD, max_sdgs: int = MAX_SDGS) -> list[tuple[int, float]]:
    """ODS asignados a una línea: [(ods, margen)], de mayor a menor; vacío si ninguno supera el umbral."""
    order = np.argsort(-margin_row)[:max_sdgs]
    return [(int(i) + 1, round(float(margin_row[i]), 4)) for i in order if margin_row[i] >= threshold]


def load_lines(conn: psycopg.Connection) -> tuple[list[int], np.ndarray]:
    rows = conn.execute(
        "SELECT id, embedding::text FROM research_line WHERE embedding IS NOT NULL ORDER BY id"
    ).fetchall()
    ids = [r[0] for r in rows]
    vectors = np.array([json.loads(r[1]) for r in rows], dtype=np.float32)
    return ids, vectors


def classify(conn: psycopg.Connection, embedder: Embedder | None = None, threshold: float = THRESHOLD) -> dict:
    embedder = embedder or Embedder(variant="fp32")
    ids, vectors = load_lines(conn)
    m = margins(vectors, *sdg_matrix(embedder))
    return {line_id: assign(row, threshold) for line_id, row in zip(ids, m, strict=True)}


def apply(conn: psycopg.Connection, assigned: dict[int, list[tuple[int, float]]]) -> dict:
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("UPDATE research_line SET sdg = '{}', sdg_scores = '{}' WHERE cardinality(sdg) > 0")
        cur.executemany(
            "UPDATE research_line SET sdg = %s::smallint[], sdg_scores = %s::real[] WHERE id = %s",
            [([s for s, _ in v], [x for _, x in v], line_id) for line_id, v in assigned.items() if v],
        )
    return summary(assigned)


def summary(assigned: dict[int, list[tuple[int, float]]]) -> dict:
    tagged = sum(1 for v in assigned.values() if v)
    per_sdg = {sdg: sum(1 for v in assigned.values() if any(s == sdg for s, _ in v)) for sdg in SDG_NAMES}
    return {
        "lineas": len(assigned),
        "con_ods": tagged,
        "sin_ods": len(assigned) - tagged,
        "lineas_por_ods": {f"{k} {SDG_NAMES[k]}": v for k, v in per_sdg.items()},
    }


def evaluate(
    conn: psycopg.Connection, assigned: dict[int, list[tuple[int, float]]], sample_path: Path = SAMPLE
) -> dict:
    """Precisión sobre la muestra etiquetada a mano: ODS asignados que el etiquetado acepta / ODS asignados."""
    sample = json.loads(sample_path.read_text(encoding="utf-8"))["lines"]
    keys = {
        (r[1], r[2], r[3]): r[0]
        for r in conn.execute(
            "SELECT l.id, u.code, g.external_id, l.name FROM research_line l JOIN research_group g ON g.id = l.group_id "
            "JOIN university u ON u.id = g.university_id"
        ).fetchall()
    }
    predicted = correct = with_label = found = lines_tagged = 0
    errors = []
    for item in sample:
        line_id = keys.get((item["university_code"], item["group_external_id"], item["name"]))
        if line_id is None:
            raise SystemExit(f"La línea de la muestra no está en la BD: {item['name']}")
        gold = set(item["sdg"])
        pred = [s for s, _ in assigned.get(line_id, [])]
        predicted += len(pred)
        correct += sum(1 for s in pred if s in gold)
        lines_tagged += bool(pred)
        with_label += bool(gold)
        found += bool(gold and set(pred) & gold)
        errors += [{"line": item["name"], "predicted": s, "accepted": sorted(gold)} for s in pred if s not in gold]
    return {
        "muestra": len(sample),
        "lineas_con_prediccion": lines_tagged,
        "ods_asignados": predicted,
        "ods_correctos": correct,
        "precision": round(correct / predicted, 3) if predicted else None,
        "lineas_con_ods_en_el_etiquetado": with_label,
        "de_ellas_con_algun_acierto": found,
        "errores": errors,
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--apply", action="store_true", help="escribe sdg y sdg_scores en research_line")
    ap.add_argument("--evaluate", action="store_true", help="precisión sobre evaluation/sdg_sample.json")
    args = ap.parse_args(argv)
    if not args.database_url:
        raise SystemExit("Falta DATABASE_URL")
    with psycopg.connect(args.database_url) as conn:
        assigned = classify(conn, threshold=args.threshold)
        report = {"umbral": args.threshold, **(apply(conn, assigned) if args.apply else summary(assigned))}
        if args.evaluate:
            report["evaluacion"] = evaluate(conn, assigned)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
