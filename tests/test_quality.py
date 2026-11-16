"""Duplicados y líneas vacías (SCRUM-39) y clasificación por ODS (SCRUM-92)."""

from __future__ import annotations

import json

import numpy as np
import psycopg
import pytest

from pipeline import dedupe, sdg

from .conftest import FakeEmbedder


def test_name_key_ignores_order_accents_and_punctuation():
    assert dedupe.name_key("García Osma, Beatriz") == dedupe.name_key("Beatriz García Osma")
    assert dedupe.name_key("Herbeck, Peter.") == dedupe.name_key("Peter Herbeck")
    assert dedupe.name_key("Pérez, Ana") != dedupe.name_key("Pérez, Anna")


@pytest.mark.parametrize(
    ("name", "empty"), [("·", True), ("--", True), ("5G", True), ("CFD", False), ("Visión por computador", False)]
)
def test_empty_line_rule(name, empty):
    assert dedupe.is_empty_line(name) is empty


def test_placeholder_description_rule():
    assert dedupe.is_placeholder("Més informació")
    assert dedupe.is_placeholder(
        "La descripció detallada del contingut d'aquesta línia d'investigació es troba inclosa en la línia general."
    )
    assert not dedupe.is_placeholder("Más información sobre los suelos agrícolas y su degradación")
    assert not dedupe.is_placeholder(None)


@pytest.mark.db
def test_dedupe_marks_duplicates_and_is_idempotent(seeded_db):
    with psycopg.connect(seeded_db) as conn, conn.transaction(force_rollback=True):
        gid, uid = conn.execute(
            "SELECT g.id, g.university_id FROM research_group g WHERE g.external_id = 'SEED-UPV-01'"
        ).fetchone()
        conn.execute(
            "INSERT INTO research_group (university_id, external_id, name, official_url, source_url) "
            "VALUES (%s, 'DUP-1', 'INSTITUTO de Sistemas Inteligentes Aplicados', 'https://example.org/d', 'https://example.org/d')",
            (uid,),
        )
        for full, norm, ext, orcid in (
            ("Ruiz Soler, Marta", "ruiz soler, marta", "mruiz", None),
            ("Marta Ruiz Soler", "marta ruiz soler", None, None),
            ("Vidal, Pau", "vidal, pau", "pvidal", "0000-0001-0000-0001"),
        ):
            conn.execute(
                "INSERT INTO researcher (university_id, external_id, full_name, normalized_name, orcid, source_url) "
                "VALUES (%s, %s, %s, %s, %s, 'https://example.org/p')",
                (uid, ext, full, norm, orcid),
            )
        for name, desc in (("·", None), ("Línea A de prueba", "Més informació"), ("Línea B", "Texto repetido igual"),
                           ("Línea C", "Texto repetido igual")):  # fmt: skip
            conn.execute(
                "INSERT INTO research_line (group_id, name, description, source_url) VALUES (%s, %s, %s, 'https://example.org/l')",
                (gid, name, desc),
            )
        found = dedupe.find(conn)
        assert [d["external_id"] for c in found["G1"] for d in c["duplicates"]] == ["DUP-1"]
        assert found["G1"][0]["keep"]["external_id"] == "SEED-UPV-01"
        r2 = [c for c in found["R2"] if c["keep"]["full_name"] == "Ruiz Soler, Marta"]
        assert r2 and r2[0]["duplicates"][0]["full_name"] == "Marta Ruiz Soler"  # se conserva el que tiene id externo
        assert found["orcid_available"] == 1 and found["R1"] == []
        assert {k: len(v) for k, v in found["lines_by_flag"].items()} == {
            "empty": 1, "placeholder_description": 1, "repeated_description": 2,
        }  # fmt: skip
        first = dedupe.apply(conn, found)
        second = dedupe.apply(conn, dedupe.find(conn))
        assert first == second == {"groups": 1, "researchers": 1, "lines": 4}
        flags = dict(
            conn.execute("SELECT name, quality_flags FROM research_line WHERE quality_flags <> '{}'").fetchall()
        )
        assert flags["·"] == ["empty"] and flags["Línea B"] == ["repeated_description"]
        assert conn.execute("SELECT duplicate_of FROM research_group WHERE external_id = 'DUP-1'").fetchone()[0] == gid
        assert "| G1 |" in dedupe.render(found, first)


# --- ODS ------------------------------------------------------------------------------------------
def test_sdg_assign_never_forces_a_label():
    row = np.full(17, -0.01)
    assert sdg.assign(row) == []  # ningún ODS claro: la línea queda sin etiquetar
    row[5], row[12], row[2], row[8] = 0.08, 0.05, 0.04, 0.036
    assert sdg.assign(row) == [(6, 0.08), (13, 0.05), (3, 0.04)]  # como mucho 3, de mayor a menor
    assert sdg.assign(row, threshold=0.06) == [(6, 0.08)]


def test_sdg_texts_cover_the_17_goals_and_sample_is_valid():
    from backend.app.sdg import SDG_NAMES

    assert sorted(sdg.SDG_TEXTS) == sorted(SDG_NAMES) == list(range(1, 18))
    sample = json.loads(sdg.SAMPLE.read_text(encoding="utf-8"))["lines"]
    assert len(sample) == 50
    assert all(set(x["sdg"]) <= set(range(1, 18)) for x in sample)
    assert len({(x["university_code"], x["group_external_id"], x["name"]) for x in sample}) == 50


def test_sdg_margins_are_centred_per_line():
    vectors = FakeEmbedder().encode(["gestión del agua", "texto sin tema"])
    sdg_vectors, owners = sdg.sdg_matrix(FakeEmbedder())
    m = sdg.margins(vectors, sdg_vectors, owners)
    assert m.shape == (2, 17) and np.allclose(m.mean(axis=1), 0, atol=1e-6)
    assert int(np.argmax(m[0])) + 1 == 6  # «agua» -> ODS 6


@pytest.mark.db
def test_sdg_classify_and_apply_write_goals_with_scores(embedded_db):
    with psycopg.connect(embedded_db) as conn, conn.transaction(force_rollback=True):
        assigned = sdg.classify(conn, embedder=FakeEmbedder(), threshold=0.2)
        report = sdg.apply(conn, assigned)
        rows = conn.execute("SELECT name, sdg, sdg_scores FROM research_line WHERE cardinality(sdg) > 0").fetchall()
        untagged = conn.execute("SELECT count(*) FROM research_line WHERE sdg = '{}'").fetchone()[0]
    assert report["con_ods"] == len(rows) > 0 and report["sin_ods"] == untagged > 0
    assert all(len(goals) == len(scores) and all(1 <= g <= 17 for g in goals) for _, goals, scores in rows)
    assert any(6 in goals for name, goals, _ in rows if "agua" in name.lower() or "hídric" in name.lower())
