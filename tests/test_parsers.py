"""Tests de los parsers con fixtures HTML guardados (SCRUM-31, 32, 34)."""

from __future__ import annotations

from datetime import UTC, datetime

from connectors.uc3m import mapper as uc3m_mapper
from connectors.uc3m import parser as uc3m
from connectors.upv import mapper as upv_mapper
from connectors.upv import parser as upv
from connectors.uv import mapper as uv_mapper
from connectors.uv import parser as uv
from tests.conftest import fixture

NOW = datetime(2026, 11, 7, tzinfo=UTC)


# --- UPV --------------------------------------------------------------------------------------
def test_upv_discovers_structure_codes():
    codes = upv.parse_structure_codes(fixture("upv/listado_lineas.html"))
    assert len(codes) == 67
    assert codes[0] == {
        "code": "IIAMA",
        "name": "Instituto Universitario de Ingeniería del Agua y del Medio Ambiente",
        "n_lines": 77,
    }
    assert len({c["code"] for c in codes}) == 67


def test_upv_lines_page():
    p = upv.parse_lines_page(fixture("upv/lineas_IIAMA.html"))
    assert p["name"] == "Instituto Universitario de Ingeniería del Agua y del Medio Ambiente"
    assert p["website"] == "http://www.iiama.upv.es"
    assert p["n_researchers"] == 54
    assert len(p["lines"]) == 77
    first = p["lines"][0]
    assert first["category"] == "CALIDAD DE AGUAS"
    assert first["name"] == "Calidad de aguas en ecosistemas acuáticos continentales"
    assert first["description"].startswith("Estudio de la calidad físico-química")


def test_upv_mapper_structure_as_group():
    p = upv.parse_lines_page(fixture("upv/lineas_IIAMA.html"))
    rec = upv_mapper.to_record("IIAMA", p, url="https://aplicat.upv.es/x", retrieved_at=NOW)
    assert rec.group_type == "institute"
    assert rec.description is None and rec.researchers == []
    assert rec.lines[0].category == "Calidad de aguas"
    assert len(rec.lines) == len({line.name.casefold() for line in rec.lines})  # sin duplicados


def test_upv_group_type_from_name():
    assert upv_mapper.group_type_from_name("Departamento De Dibujo") == "department"
    assert upv_mapper.group_type_from_name("Centro de Investigación en Gestión") == "centre"
    assert upv_mapper.group_type_from_name("Institut Universitari Valencià d'IA") == "institute"


# --- UV ---------------------------------------------------------------------------------------
def test_uv_discovery_links():
    assert len(uv.parse_subarea_links(fixture("uv/indice_grupos.html"))) == 6
    links = uv.parse_group_links(fixture("uv/subarea_tecnologies_fabricacio.html"))
    assert len(links) == 36
    assert "1286263401233" in links


def test_uv_group_page():
    p = uv.parse_group_page(fixture("uv/grupo_1286263401233.html"))
    assert (p["name"], p["acronym"]) == ("Grup Interacció humà-robot", "HRI")
    assert p["area"] == "Món digital, indústria i espai"
    assert p["description"].startswith("El grup HRI centra")
    assert [line["external_id"] for line in p["lines"]] == ["1286263429218", "1286263445149"]
    assert [(x["full_name"], x["role"], x["external_id"]) for x in p["people"]] == [
        ("GIRBES JUAN, VICENT", "director", "girjuan"),
        ("PEREZ SOLER, JOAQUIN", "collaborator", "jopeso3"),
    ]
    # "Persones de contacte" no es pertenencia al grupo
    assert p["ignored_people_sections"] == ["persones de contacte"]


def test_uv_never_keeps_emails():
    rec = uv_mapper.to_record(
        "1", uv.parse_group_page(fixture("uv/grupo_1286263401233.html")), url="https://www.uv.es/x", retrieved_at=NOW
    )
    assert "@" not in rec.model_dump_json()


# --- UC3M -------------------------------------------------------------------------------------
def test_uc3m_discovery_links():
    assert len(uc3m.parse_area_links(fixture("uc3m/home.html"))) == 6
    links = uc3m.parse_group_links(fixture("uc3m/area_engineering.html"))
    assert len(links) > 40
    assert all(u.startswith("https://www.uc3m.es/ss/Satellite/GruposInvestigacion/en/Detalle/") for u in links.values())


def test_uc3m_group_page_and_director_matching():
    p = uc3m.parse_group_page(fixture("uc3m/grupo_polymer_composites.html"))
    assert p["name"] == "Polymer Composites and Interphases"
    assert p["area"] == "Engineering"
    assert p["vivo_id"] == "grp2281"
    assert len(p["lines"]) == 6
    assert p["lines"][0] == {
        "name": "Design and implementation of new nanocomposite materials, thermoplastic matrix multifunctional "
        "materials (electronic, mechanical and thermal characterization)",
        "category": None,
    }
    directors = [x for x in p["people"] if x["role"] == "director"]
    # "Francisco Javier González Benito" (cabecera) == "González Benito, Francisco Javier" (miembros)
    assert directors == [{"full_name": "González Benito, Francisco Javier", "role": "director"}]
    assert len(p["people"]) == 11
    rec = uc3m_mapper.to_record("1418666185270", p, url="https://www.uc3m.es/x", retrieved_at=NOW)
    assert rec.external_id == "uc3m-1418666185270"  # id de uc3m.es, no el VIVO (no es fiable)


def test_uc3m_relative_website_is_made_absolute():
    html = fixture("uc3m/grupo_polymer_composites.html").replace(
        "https://www.uc3m.es/research-groups/polymer-composites-interphases", "/research/gotl"
    )
    p = uc3m.parse_group_page(html)
    assert p["website"] == "https://www.uc3m.es/research/gotl"
    uc3m_mapper.to_record("1", p, url="https://www.uc3m.es/x", retrieved_at=NOW)  # valida sin error


def test_uv_work_team_section_counts_as_membership():
    html = fixture("uv/grupo_1286263401233.html").replace(">Col·laboradors/es<", ">Equip de treball<")
    p = uv.parse_group_page(html)
    assert ("PEREZ SOLER, JOAQUIN", "member") in [(x["full_name"], x["role"]) for x in p["people"]]


def test_uv_lines_in_paragraph_layout():
    p = uv.parse_group_page(fixture("uv/grupo_lineas_en_parrafos.html"))
    assert p["lines"], "la maquetación <p><a>…</a></p><p>…</p> también debe dar líneas"
    assert p["lines"][0]["name"].startswith("Continguts i Formats Audiovisuals")
    assert p["lines"][0]["description"].startswith("Hi ha una tendència")


def test_uv_external_researchers_section():
    html = fixture("uv/grupo_personal_no_uv.html")
    p = uv.parse_group_page(html)
    # Regresión: el nombre del grupo no debe ser sustituido por el de un investigador externo
    assert p["name"].startswith("Grup") and p["name"] in html
    externals = [x for x in p["people"] if x["external_id"] is None and x["profile_url"] is None]
    assert externals, "Personal investigador no UV debe incluirse"
    assert all(x["role"] in {"collaborator", "member"} for x in externals)
    assert all(" - " not in x["full_name"] for x in externals)


def test_uc3m_numbered_text_lines():
    p = uc3m.parse_group_page(fixture("uc3m/grupo_lineas_numeradas.html"))
    names = [x["name"] for x in p["lines"]]
    assert "Spray-pirolysis for the production of nanoparticles" in names
    assert "Nickel based alloys" in names
    assert not any(n.startswith(("1", "2")) for n in names)  # numeración eliminada
    cats = {x["name"]: x["category"] for x in p["lines"]}
    assert cats["Atomization"] == "Special production and characterization techniques"
    assert cats["Nickel based alloys"] == "Materials"


# --- Capacidades (SCRUM-128) -------------------------------------------------------------------
def test_upv_capabilities_from_structure_page():
    caps = upv.parse_capabilities(fixture("upv/estructura_PRHLT.html"))
    kinds = {c["kind"] for c in caps}
    assert caps and kinds <= {"service", "technology"} and "service" in kinds
    assert all(c["url"].startswith("https://aplicat.upv.es/exploraupv/ficha-") for c in caps)
    assert not any(c["url"].count("ficha-proyecto") for c in caps)  # los proyectos no son capacidades
    assert not any(c["name"][:1].isupper() and "-20" in c["name"][:12] for c in caps)  # sin "K9103-2006 - "


def test_upv_service_page_description_and_mapper():
    desc = upv.parse_service_page(fixture("upv/servicio_52229.html"))
    assert desc and desc.startswith("La detección rápida y fiable de microorganismos")
    p = upv.parse_lines_page(fixture("upv/lineas_IIAMA.html"))
    p["capabilities"] = [
        {"name": "Detección rápida", "kind": "service", "description": desc,
         "url": "https://aplicat.upv.es/exploraupv/ficha-servicio/capacidad/52229"},
        {"name": "detección RÁPIDA", "kind": "service", "url": None},  # duplicado por nombre: se descarta
    ]  # fmt: skip
    rec = upv_mapper.to_record("IIAMA", p, url="https://aplicat.upv.es/x", retrieved_at=NOW)
    assert len(rec.capabilities) == 1 and rec.capabilities[0].kind == "service"
    assert str(rec.capabilities[0].source_url).endswith("/capacidad/52229")


# --- Investigadores (SCRUM-138) ----------------------------------------------------------------
def test_upv_project_ids_most_recent_first():
    ids = upv.parse_project_ids(fixture("upv/lineas_IIAMA.html"))
    assert ids and len(ids) == len(set(ids)) and all(i.isdigit() for i in ids)
    assert ids == sorted(ids, key=lambda i: (len(i), i), reverse=True)


def test_upv_project_responsible_and_mapper():
    names = upv.parse_project_responsibles(fixture("upv/proyecto_20060883.html"))
    assert names == ["Ferrer Polo José"]
    p = upv.parse_lines_page(fixture("upv/lineas_IIAMA.html"))
    p["researchers"] = names
    rec = upv_mapper.to_record("IIAMA", p, url="https://aplicat.upv.es/x", retrieved_at=NOW)
    assert [r.full_name for r in rec.researchers] == ["Ferrer Polo José"]
    assert rec.researchers[0].position == "Responsable científico de proyecto"


def test_uv_capabilities_from_objectius_ct():
    p = uv.parse_group_page(fixture("uv/grupo_1286263401233.html"))
    assert len(p["capabilities"]) == 4 and {c["kind"] for c in p["capabilities"]} == {"capability"}
    assert p["capabilities"][2]["name"].startswith("Teleoperació assistida")
    rec = uv_mapper.to_record("1286263401233", p, url="https://www.uv.es/x", retrieved_at=NOW)
    assert len(rec.capabilities) == 4 and rec.capabilities[0].source_url is None  # hereda la del grupo
