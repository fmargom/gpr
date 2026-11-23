"""SCRUM-137: extractores de organigramas (fixtures HTML reales) y carga de la jerarquía."""

from __future__ import annotations

import csv

import psycopg
import pytest

from pipeline import units as U
from pipeline.load import load_units
from tests.conftest import FIXTURES, fixture


def _f(name: str) -> str:
    return fixture(f"units/{name}")


def test_normalize_aliases():
    assert U.normalize("Dpto. de Química") == U.normalize("QUIMICA") == "quimica"
    assert U.normalize("Departament de Matemàtiques") == "matematiques"
    assert U.normalize("Departamento de Física Aplicada") == "fisica aplicada"
    assert U.normalize("Departament d'Informàtica") == "informatica"
    assert U.similarity("Química Analítica,Quím.Física e Ing.Quím", "Quimica Analitica Quim Fisica e Ing Quim") > 0.95
    assert U.similarity("Física Aplicada", "Física Teórica") < U.FUZZY_THRESHOLD


@pytest.mark.parametrize(
    ("parser", "fx", "kind", "minimum", "example"),
    [
        (U.parse_upv_centres, "upv_centros.html", "school", 14, "Escuela Técnica Superior de Ingeniería Informática"),
        (U.parse_upv_departments, "upv_departamentos.html", "department", 40, "Departamento de Matemática Aplicada"),
        (U.parse_uv_centres, "uv_centros.html", "faculty", 18, "Facultat de Química"),
        (U.parse_uv_departments, "uv_departamentos.html", "department", 80, "Matemàtiques"),
        (U.parse_uv_institutes, "uv_institutos.html", "institute", 25, "Institut de Física Corpuscular (IFIC)"),
        (U.parse_uc3m_centres, "uc3m_centros.html", "faculty", 4, "Facultad de Ciencias de la Salud"),
        (U.parse_uc3m_departments, "uc3m_departamentos.html", "department", 28, "Ingeniería Telemática"),
        (U.parse_ugr_centres, "ugr_centros.html", "faculty", 20, "Facultad de Ciencias"),
        (U.parse_ugr_departments, "ugr_departamentos.html", "department", 120, "Departamento de Álgebra"),
        (
            U.parse_ugr_institutes,
            "ugr_institutos.html",
            "institute",
            20,
            "Instituto Universitario de Investigación del Agua",
        ),
        (U.parse_upm_centres, "upm_centros.html", "school", 15, "Escuela Técnica Superior de Arquitectura"),
        (U.parse_upm_departments, "upm_departamentos.html", "department", 50, "COMPOSICIÓN ARQUITECTÓNICA"),
        (U.parse_ua_centres, "ua_centros.html", "faculty", 7, "Facultad de Derecho"),
        (U.parse_ua_departments, "ua_departamentos.html", "department", 55, "Marketing"),
        (U.parse_ua_institutes, "ua_institutos.html", "institute", 15, "I.U. Electroquímica"),
        (U.parse_unirioja_centres, "unirioja_centros.html", "faculty", 5, "Facultad de Ciencia y Tecnología"),
        (U.parse_unirioja_departments, "unirioja_departamentos.html", "department", 10, "Departamento de Química"),
        (U.parse_uah_centres, "uah_centros.html", "faculty", 8, "Facultad de Ciencias"),
        (U.parse_uah_departments, "uah_departamentos.html", "department", 20, "Geología, Geografía y Medio Ambiente"),
        (U.parse_ubu_centres, "ubu_centros.html", "faculty", 6, "Facultad de Derecho"),
        (U.parse_ubu_departments, "ubu_departamentos.html", "department", 15, "Departamento de Derecho Privado"),
    ],
)
def test_parsers_on_real_fixtures(parser, fx, kind, minimum, example):
    found = parser(_f(fx), "https://example.org/")
    assert len(found) >= minimum
    assert any(u.type == kind for u in found)
    assert example in {u.name for u in found}
    assert all(u.type in U.TYPES and u.name for u in found)


def test_upv_institutes_json():
    found = U.parse_upv_institutes((FIXTURES / "units/upv_institutos.json").read_text(encoding="utf-8"), "x")
    assert len(found) >= 10 and all(u.type == "institute" for u in found)


def test_ugr_sede_and_upm_and_ubu_parents():
    assert U.parse_ugr_sede(_f("ugr_departamento_algebra.html")) == "Facultad de Ciencias"
    upm = {u.name: u.parent_name for u in U.parse_upm_departments(_f("upm_departamentos.html"), "x")}
    assert upm["COMPOSICIÓN ARQUITECTÓNICA"] == "Escuela Técnica Superior de Arquitectura"
    assert upm["BIOTECNOLOGÍA - BIOLOGÍA VEGETAL"] is None or "Escuela" in upm["BIOTECNOLOGÍA - BIOLOGÍA VEGETAL"]
    ubu = U.parse_ubu_departments(_f("ubu_departamentos.html"), "https://www.ubu.es/x")
    centres = U.parse_ubu_centres(_f("ubu_centros.html"), "https://www.ubu.es/x")
    resolved = {u.name: u.parent_name for u in U.resolve_parents(centres + ubu)}
    assert resolved["Departamento de Derecho Privado"] == "Facultad de Derecho"
    assert resolved["Química"] is None  # no se inventa una facultad


def test_resolve_parents_drops_unknown_and_dedupes():
    units = [
        U.Unit("Facultad de Ciencias", "faculty"),
        U.Unit("Departamento de Álgebra", "department", "FACULTAD DE CIENCIAS"),
        U.Unit("Dpto. de Álgebra", "department", "Facultad de Ciencias"),
        U.Unit("Departamento de Zoología", "department", "Edificio Politécnico"),
    ]
    out = {u.name: u.parent_name for u in U.resolve_parents(units)}
    assert out == {
        "Facultad de Ciencias": None,
        "Departamento de Álgebra": "Facultad de Ciencias",
        "Departamento de Zoología": None,
    }


def test_write_and_read_csv(tmp_path):
    path = U.write_csv(
        "UGR", [U.Unit("Facultad de Ciencias", "faculty", None, "u")], "2026-11-23T00:00:00+00:00", tmp_path
    )
    rows = U.read_csv(path)
    assert rows[0]["method"] == "scraped" and list(rows[0]) == U.COLUMNS
    assert not U.is_manual(path)


@pytest.mark.db
def test_load_units_is_idempotent(seeded_db, tmp_path):
    with (tmp_path / "UPV.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(U.COLUMNS)
        w.writerow(["Escuela Test 137", "school", "", "https://www.upv.es/x", "2026-11-23T00:00:00+00:00", "manual"])
        w.writerow(
            [
                "Departamento de Test 137",
                "department",
                "Escuela Test 137",
                "https://www.upv.es/y",
                "2026-11-23T00:00:00+00:00",
                "manual",
            ]
        )
    with psycopg.connect(seeded_db) as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM university WHERE code = 'UPV'")
        uid = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO research_group (university_id, external_id, name, group_type, parent_unit, official_url, "
            "source_url) VALUES (%s, 'T137', 'Grupo T137', 'group', 'DPTO. DE TEST 137', 'u', 'u') RETURNING id",
            (uid,),
        )
        gid = cur.fetchone()[0]
        first = load_units(cur, tmp_path)
        second = load_units(cur, tmp_path)
        assert first["with_parent"] == second["with_parent"] == 1
        cur.execute("SELECT count(*) FROM organizational_unit WHERE name LIKE '%%Test 137'")
        assert cur.fetchone()[0] == 2
        cur.execute(
            "SELECT p.name, ou.name FROM research_group g JOIN organizational_unit ou ON ou.id = g.unit_id "
            "JOIN organizational_unit p ON p.id = ou.parent_unit_id WHERE g.id = %s",
            (gid,),
        )
        assert cur.fetchone() == ("Escuela Test 137", "Departamento de Test 137")
        conn.rollback()  # no deja datos de prueba
