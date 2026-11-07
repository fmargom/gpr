"""Tests de limpieza (SCRUM-38) y del formato común (SCRUM-30)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from connectors.models import GroupRecord, LineRecord, ResearcherRecord
from pipeline.clean import clean_text, detect_language, has_html, normalize_person_name, pretty_name


def test_clean_text_removes_html_entities_and_spaces():
    assert clean_text("<p>Hola&nbsp; <b>mundo</b></p>\n ") == "Hola mundo"
    assert clean_text("Línea con punto final .. ") == "Línea con punto final."
    assert clean_text("Puntos suspensivos...") == "Puntos suspensivos..."
    assert clean_text("   ") is None
    assert not has_html(clean_text("<div>x</div>"))


def test_detect_language():
    assert detect_language("Estudio de la calidad de las aguas continentales y de los sedimentos.") == "es"
    assert detect_language("El grup centra la seua investigació en el desenvolupament de sistemes.") == "ca"
    assert detect_language("Design and implementation of new nanocomposite materials.") == "en"
    assert detect_language("IA") is None


def test_person_names():
    assert pretty_name("GIRBES JUAN, VICENT") == "Girbes Juan, Vicent"
    assert pretty_name("GARCIA DE LA TORRE, ANA") == "Garcia de la Torre, Ana"
    assert pretty_name("González Benito, Francisco Javier") == "González Benito, Francisco Javier"
    assert normalize_person_name("Calvo Pascual, Mª Araceli") == "calvo pascual, ma araceli"


def _group(**kw) -> GroupRecord:
    base = dict(
        university_code="UV",
        external_id="1",
        name="Grupo",
        official_url="https://www.uv.es/g",
        source_url="https://www.uv.es/g",
        retrieved_at=datetime.now(UTC),
    )
    return GroupRecord(**{**base, **kw})


def test_model_blank_to_none_and_dedup():
    g = _group(
        description="   ",
        lines=[LineRecord(name="IA"), LineRecord(name="ia"), LineRecord(name="Robótica", description="")],
        researchers=[
            ResearcherRecord(full_name="Ana", role="member"),
            ResearcherRecord(full_name="ANA", role="director"),
        ],
    )
    assert g.description is None
    assert [line.name for line in g.lines] == ["IA", "Robótica"]
    assert g.lines[1].description is None
    assert [(p.full_name, p.role) for p in g.researchers] == [("ANA", "director")]


def test_model_rejects_unknown_university_and_missing_url():
    with pytest.raises(ValidationError):
        _group(university_code="UGR")
    with pytest.raises(ValidationError):
        _group(official_url="no-es-una-url")
