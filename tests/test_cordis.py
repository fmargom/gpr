"""Tests de proyectos CORDIS (SCRUM-105): filtrado por PIC/nombre, parseo, vinculación, CSV y carga. Sin red."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from decimal import Decimal

import numpy as np
import psycopg
import pytest

from pipeline import cordis_link, cordis_source, enrich_cordis
from pipeline.cordis_load import load as load_projects
from pipeline.load import load as load_dataset
from tests.conftest import FIXTURES
from tests.test_pipeline_db import dataset  # noqa: F401  (fixture reutilizado)

NOW = datetime(2026, 11, 21, tzinfo=UTC)
SRC = FIXTURES / "cordis"
AXES = ["plasma|propulsion|space", "water|hydrolog|climate", "polymer|composite", "law|legal"]


def fake_embed(texts: list[str]) -> np.ndarray:
    """Un eje por tema + un componente común (simula el coseno base alto de e5)."""
    import re

    out = np.zeros((len(texts), len(AXES) + 1), dtype=np.float32)
    for i, t in enumerate(texts):
        out[i, -1] = 1.0
        for j, pat in enumerate(AXES):
            out[i, j] = 2.0 * len(re.findall(pat, t.lower()))
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def _write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def mini_dataset(tmp_path):
    d = tmp_path / "ds"
    d.mkdir()
    g = {"acronym": "", "group_type": "group", "description": "", "area": "", "parent_unit": ""}
    _write(d / "groups.csv", [
        {"university_code": "UC3M", "external_id": "ep2", "name": "Plasmas and Space Propulsion Team", **g},
        {"university_code": "UC3M", "external_id": "law", "name": "Legal studies group", **g},
        {"university_code": "UC3M", "external_id": "poly", "name": "Polymer composites", **g},
        {"university_code": "UPV", "external_id": "iiama", "name": "Instituto de Ingeniería del Agua", **g},
        {"university_code": "UPV", "external_id": "law2", "name": "Legal group", **g},
    ])  # fmt: skip
    _write(d / "lines.csv", [
        {"university_code": "UPV", "group_external_id": "iiama", "name": "Hydrology and climate change"},
        {"university_code": "UC3M", "group_external_id": "ep2", "name": "Electric propulsion, plasma"},
    ])  # fmt: skip
    return d


def test_parse_helpers():
    assert cordis_source.parse_decimal("2073781,25") == Decimal("2073781.25")
    assert cordis_source.parse_decimal("") is None
    assert cordis_source.parse_date("2023-01-01 00:00").isoformat() == "2023-01-01"
    assert cordis_source.map_role("coordinator") == "coordinator"
    assert cordis_source.map_role("partner") == "participant"
    assert cordis_source.map_role("") == "unknown"
    assert cordis_source.norm_name("Universitat Politècnica de València") == "universitat politecnica de valencia"


def test_participations_by_pic_and_name():
    names = {cordis_source.norm_name("Universitat Politècnica de València"): "UPV"}
    parts = cordis_source.parse_participations(cordis_source.read_csv(SRC, "organization.csv"), names, {"UPV", "UC3M"})
    got = {(p.university_code, p.external_id, p.role) for p in parts}
    assert got == {
        ("UC3M", "101000001", "coordinator"),  # por PIC
        ("UPV", "101000002", "participant"),  # PIC desconocido, nombre exacto con tildes
        ("UPV", "101000003", "participant"),  # 'partner' -> participant
    }  # Salamanca y la empresa quedan fuera


def test_parse_project_cleans_fields():
    row = next(r for r in cordis_source.read_csv(SRC, "project.csv") if r["id"] == "101000001")
    p = cordis_source.parse_project(row, NOW)
    assert p.title == "Plasma thrusters for space propulsion"
    assert p.description.startswith("Electric propulsion")  # sin la comilla espuria de CORDIS
    assert p.budget_eur == Decimal("2073781.25")
    assert p.programme == "HORIZON" and p.funding_scheme == "HORIZON-RIA"
    assert p.url == "https://cordis.europa.eu/project/id/101000001"


def test_link_requires_threshold_and_margin():
    groups = {("U", "a"): "plasma propulsion", ("U", "b"): "water climate", ("U", "c"): "legal"}
    projects = {
        "1": {"title": "plasma space propulsion", "description": None, "source_url": "x1"},
        "2": {"title": "water hydrology climate", "description": None, "source_url": "x2"},
        "3": {"title": "something else entirely", "description": None, "source_url": "x3"},
    }
    parts = [{"university_code": "U", "external_id": k, "role": "participant"} for k in projects]
    links, audit = cordis_link.link(parts, projects, groups, fake_embed, threshold=0.05, min_cosine=0.5)
    assert {(x.external_id, x.group_external_id) for x in links} == {("1", "a"), ("2", "b")}
    assert all(x.role == "unknown" and x.method == "semantic" for x in links)
    assert len(audit) == 9 and sum(a["accepted"] for a in audit) == 2
    # Umbral imposible: nada vinculado.
    assert cordis_link.link(parts, projects, groups, fake_embed, threshold=0.99)[0] == []


def test_enrich_writes_csvs(mini_dataset, tmp_path):
    out = tmp_path / "out"
    m = enrich_cordis.enrich(
        mini_dataset,
        {"HORIZON": SRC},
        embed=fake_embed,
        threshold=0.05,
        min_cosine=0.5,
        out_dir=out,
        now=NOW,
        log=lambda _: None,
    )
    assert m["counts"]["projects"] == 2  # 101000003 no está en project.csv; Salamanca no es del catálogo
    assert m["by_university"]["UC3M"]["coordinator"] == 1
    rows = list(csv.DictReader((out / "projects_groups.csv").open(encoding="utf-8")))
    assert {(r["university_code"], r["group_external_id"]) for r in rows} == {("UC3M", "ep2"), ("UPV", "iiama")}
    for kind, cols in enrich_cordis.COLUMNS.items():
        with (out / f"{kind}.csv").open(encoding="utf-8") as fh:
            assert next(csv.reader(fh)) == cols
    assert json.loads((out / "projects_manifest.json").read_text(encoding="utf-8"))["source"] == "cordis"


def test_enrich_without_link(mini_dataset, tmp_path):
    m = enrich_cordis.enrich(mini_dataset, {"HORIZON": SRC}, embed=None, out_dir=tmp_path, now=NOW, log=print)
    assert m["counts"]["projects_groups"] == 0 and m["link"]["enabled"] is False


def test_load_projects_is_idempotent(seeded_db, dataset):  # noqa: F811
    out, _ = dataset
    with (out / "groups.csv").open(encoding="utf-8") as fh:
        grp = next(r for r in csv.DictReader(fh) if r["university_code"] == "UC3M")
    rec = cordis_source.parse_project(next(cordis_source.read_csv(SRC, "project.csv")), NOW)
    _write(out / "projects.csv", [rec.model_dump(mode="json")])
    link = cordis_link.GroupLink(university_code="UC3M", group_external_id=grp["external_id"],
                                 external_id=rec.external_id, score=0.05, source_url=rec.source_url)  # fmt: skip
    _write(out / "projects_groups.csv", [link.model_dump(mode="json")])
    with psycopg.connect(seeded_db) as conn:
        load_dataset(conn, out)
        first = load_projects(conn, out)
        second = load_projects(conn, out)
        n_gp = conn.execute(
            "SELECT count(*) FROM group_project gp JOIN project p ON p.id = gp.project_id "
            "WHERE p.source = 'cordis' AND p.external_id = %s", (rec.external_id,)
        ).fetchone()[0]  # fmt: skip
        n_src = conn.execute("SELECT count(*) FROM source_record WHERE source_name = 'cordis'").fetchone()[0]
    assert first == second
    assert n_gp == 1 and n_src >= 1
