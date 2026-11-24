"""Tests de dataset + carga (SCRUM-35, 36) y de permisos de la Data API (SCRUM-58)."""

from __future__ import annotations

import csv
from datetime import UTC, datetime

import psycopg
import pytest

from connectors.uc3m import mapper as uc3m_mapper
from connectors.uc3m import parser as uc3m
from connectors.upv import mapper as upv_mapper
from connectors.upv import parser as upv
from connectors.uv import mapper as uv_mapper
from connectors.uv import parser as uv
from pipeline.build_dataset import build
from pipeline.load import load
from tests.conftest import fixture

NOW = datetime(2026, 11, 7, tzinfo=UTC)


@pytest.fixture
def dataset(tmp_path):
    """Dataset real en miniatura: 1 grupo por universidad, a partir de los fixtures HTML."""
    raw = tmp_path / "raw"
    raw.mkdir()
    records = {
        "UPV": upv_mapper.to_record(
            "IIAMA", upv.parse_lines_page(fixture("upv/lineas_IIAMA.html")),
            url="https://aplicat.upv.es/exploraupv/ficha-investigacion/linea_investigacion/IIAMA", retrieved_at=NOW,
        ),
        "UV": uv_mapper.to_record(
            "1286263401233", uv.parse_group_page(fixture("uv/grupo_1286263401233.html")),
            url="https://www.uv.es/oferta-cientific-tecnologica/ca/g/GrupsInves.html?id=1286263401233",
            retrieved_at=NOW,
        ),
        "UC3M": uc3m_mapper.to_record(
            "1418666185270", uc3m.parse_group_page(fixture("uc3m/grupo_polymer_composites.html")),
            url="https://www.uc3m.es/ss/Satellite/GruposInvestigacion/en/Detalle/Organismo_C/1418666185270/x",
            retrieved_at=NOW,
        ),
    }  # fmt: skip
    for code, rec in records.items():
        (raw / f"{code}.jsonl").write_text(rec.model_dump_json() + "\n", encoding="utf-8")
    out = tmp_path / "dataset"
    manifest = build("test", raw_dir=raw, out_dir=out)
    return out, manifest


def test_build_dataset_cleans_and_counts(dataset):
    out, manifest = dataset
    assert manifest["counts"]["groups"] == 3
    assert manifest["records_with_html"] == 0
    with (out / "groups.csv").open(encoding="utf-8") as fh:
        groups = {r["university_code"]: r for r in csv.DictReader(fh)}
    assert groups["UV"]["language"] == "ca"
    assert groups["UC3M"]["language"] == "en"
    assert groups["UPV"]["language"] == "es"
    with (out / "researchers.csv").open(encoding="utf-8") as fh:
        names = {r["full_name"] for r in csv.DictReader(fh)}
    assert "Girbes Juan, Vicent" in names  # mayúsculas normalizadas
    # SCRUM-128: las capacidades de UV (Objectius CT) heredan la URL de la ficha del grupo
    with (out / "capabilities.csv").open(encoding="utf-8") as fh:
        caps = list(csv.DictReader(fh))
    assert manifest["counts"]["capabilities"] == len(caps) == 4
    assert {c["university_code"] for c in caps} == {"UV"} and all("GrupsInves" in c["source_url"] for c in caps)


@pytest.mark.db
def test_load_is_idempotent(seeded_db, dataset):
    out, manifest = dataset
    with psycopg.connect(seeded_db) as conn:
        first = load(conn, out)
        second = load(conn, out)
    assert first == second  # 2ª ejecución: mismos totales, sin duplicados
    assert first["groups"]["en_dataset"] == 3
    assert first["lines"]["en_dataset"] == manifest["counts"]["lines"]
    assert first["capabilities"]["en_dataset"] == 4
    with psycopg.connect(seeded_db) as conn:
        ror, city = conn.execute("SELECT ror_id, city FROM university WHERE code = 'UC3M'").fetchone()
        director = conn.execute(
            """SELECT r.full_name FROM group_researcher gr JOIN researcher r ON r.id = gr.researcher_id
               JOIN research_group g ON g.id = gr.group_id
               WHERE g.external_id = 'uc3m-1418666185270' AND gr.role = 'director'"""
        ).fetchone()[0]
    assert (ror, city) == ("https://ror.org/03ths8210", "Madrid")
    assert director == "González Benito, Francisco Javier"


@pytest.mark.db
def test_anon_role_is_read_only_and_hides_embeddings(seeded_db):
    with psycopg.connect(seeded_db, autocommit=True) as conn:
        conn.execute("SET ROLE anon")
        assert conn.execute("SELECT count(*) FROM university").fetchone()[0] >= 3
        assert conn.execute("SELECT count(name) FROM research_line").fetchone()[0] > 0
        for stmt in (
            "SELECT embedding FROM research_line LIMIT 1",
            "SELECT search_tsv FROM research_group LIMIT 1",
            "INSERT INTO university (code, name, city, source_url) VALUES ('X', 'x', 'x', 'x')",
            "UPDATE research_group SET name = 'x'",
            "DELETE FROM group_researcher",
            "SELECT * FROM search_lexical('agua')",
            """SELECT * FROM search_concepts('[["agua"]]')""",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(stmt)


@pytest.mark.db
def test_schema_v3_is_idempotent_and_public_read_only(seeded_db):
    """SCRUM-98: tablas nuevas; el esquema y la RLS se pueden reaplicar; anon lee pero no ve embeddings."""
    from tests.conftest import ROOT

    with psycopg.connect(seeded_db, autocommit=True) as conn:
        for f in ("create_schema.sql", "rls.sql", "stats.sql"):  # 2ª aplicación sin errores
            conn.execute((ROOT / "db" / f).read_text(encoding="utf-8"))
        g = conn.execute("SELECT id FROM research_group LIMIT 1").fetchone()[0]
        p = conn.execute(
            """INSERT INTO project (source, external_id, title, source_url) VALUES ('test', 'P1', 'Proyecto', 'x')
               ON CONFLICT (source, external_id) DO UPDATE SET title = EXCLUDED.title RETURNING id"""
        ).fetchone()[0]
        conn.execute("INSERT INTO group_project VALUES (%s, %s, 'coordinator', 'x') ON CONFLICT DO NOTHING", (g, p))
        o = conn.execute(
            """INSERT INTO opportunity (type, title, status, url, source, source_url)
               VALUES ('phd', 'Contrato FPI', 'open', 'https://example.org/o', 'test', 'x')
               ON CONFLICT (source, url) DO UPDATE SET title = EXCLUDED.title RETURNING id"""
        ).fetchone()[0]
        conn.execute("INSERT INTO opportunity_group VALUES (%s, %s, 0.8) ON CONFLICT DO NOTHING", (o, g))
        conn.execute(
            """INSERT INTO source_record (entity_type, entity_id, source_name, source_url, raw_hash)
               VALUES ('project', %s, 'test', 'x', 'h') ON CONFLICT DO NOTHING""",
            (p,),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "INSERT INTO opportunity (status, title, url, source, source_url) VALUES ('x','t','u','s','x')"
            )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute("INSERT INTO publication (title, source_url) VALUES ('sin id', 'x')")

        conn.execute("SET ROLE anon")
        assert conn.execute("SELECT count(*) FROM group_project").fetchone()[0] >= 1
        assert conn.execute("SELECT title, status FROM opportunity WHERE id = %s", (o,)).fetchone() == (
            "Contrato FPI",
            "open",
        )
        conn.execute("SELECT image_url, image_credit, logo_url, latitude FROM university LIMIT 1")
        conn.execute("SELECT count(*) FROM source_record")
        for stmt in (
            "SELECT embedding FROM opportunity LIMIT 1",
            "SELECT embedding FROM project LIMIT 1",
            "INSERT INTO source_record (entity_type, entity_id, source_name, source_url) VALUES ('a', 1, 'b', 'c')",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(stmt)
        conn.execute("RESET ROLE")
        conn.execute("DELETE FROM project WHERE source = 'test'")
        conn.execute("DELETE FROM opportunity WHERE source = 'test'")
        conn.execute("DELETE FROM source_record WHERE source_name = 'test'")


@pytest.mark.db
def test_load_marks_missing_groups_inactive(seeded_db, dataset):
    """SCRUM-126: un grupo que desaparece de la fuente queda active=false (solo en universidades del dataset)."""
    out, _ = dataset
    with psycopg.connect(seeded_db) as conn:
        conn.execute(
            """INSERT INTO university (code, name, city, source_url)
               VALUES ('ZZTEST', 'Universidad ausente', 'Nowhere', 'https://example.org')
               ON CONFLICT (code) DO NOTHING"""
        )
        for code, ext in (("UV", "GONE-126"), ("ZZTEST", "KEEP-126")):
            conn.execute(
                """INSERT INTO research_group (university_id, external_id, name, official_url, source_url)
                   SELECT id, %s, 'x', 'https://example.org', 'https://example.org' FROM university WHERE code = %s
                   ON CONFLICT (university_id, external_id) DO UPDATE SET active = true""",
                (ext, code),
            )
        conn.commit()
        report = load(conn, out)
        rows = dict(conn.execute("SELECT external_id, active FROM research_group WHERE external_id LIKE '%-126'"))
        loaded = conn.execute(
            "SELECT bool_and(active), bool_and(last_seen_at IS NOT NULL) FROM research_group "
            "WHERE external_id = 'uc3m-1418666185270'"
        ).fetchone()
        conn.execute("DELETE FROM university WHERE code = 'ZZTEST'")
        conn.execute("DELETE FROM research_group WHERE external_id = 'GONE-126'")
        conn.commit()
    assert rows == {"GONE-126": False, "KEEP-126": True}
    assert loaded == (True, True)
    assert report["groups"]["inactivos_en_bd"] >= 1


@pytest.mark.db
def test_load_replaces_capabilities_no_longer_published(seeded_db, dataset):
    """SCRUM-128: una capacidad que la fuente deja de publicar desaparece del grupo al recargar."""
    out, _ = dataset
    with psycopg.connect(seeded_db) as conn:
        load(conn, out)
        rows = (out / "capabilities.csv").read_text(encoding="utf-8").splitlines()
        (out / "capabilities.csv").write_text("\n".join(rows[:-1]) + "\n", encoding="utf-8")
        load(conn, out)
        n = conn.execute(
            "SELECT count(*) FROM capability c JOIN research_group g ON g.id = c.group_id "
            "WHERE g.external_id = '1286263401233'"
        ).fetchone()[0]
        seed = conn.execute("SELECT count(*) FROM capability c JOIN research_group g ON g.id = c.group_id "
                            "WHERE g.external_id LIKE 'SEED-%'").fetchone()[0]  # fmt: skip
    assert n == 3 and seed == 4  # los grupos que no vienen en el dataset no se tocan
