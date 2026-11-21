"""Tests de las oportunidades AEI y BDNS (SCRUM-107) con fixtures guardados; sin red."""

from __future__ import annotations

import json
from datetime import date

import httpx
import psycopg
import pytest

from pipeline.opportunities import aei, bdns
from pipeline.opportunities.load import dedupe, upsert
from pipeline.opportunities.model import OpportunityRecord, classify, compute_status, is_relevant
from tests.conftest import fixture

TODAY = date(2026, 11, 21)


# --- taxonomía -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Ayudas para contratos Ramón y Cajal (RYC) 2026", ("postdoc", "postdoc")),
        ("Ayudas para contratos Juan de la Cierva 2026", ("postdoc", "postdoc")),
        ("Ayudas para la Formación de Profesorado Universitario (FPU) 2026", ("phd", "doctorado")),
        ("Convocatoria de contratos predoctorales FPI asociados a proyectos", ("phd", "doctorado")),
        ("Ayudas para contratos Torres Quevedo (PTQ) 2026", ("contract", None)),
        ("PRÁCTICAS BECADAS EN EL DEPARTAMENTO DE TECNOLOGÍA INFORMÁTICA", ("internship", "grado")),
        ("Becas para la realización de Trabajos de Final de Grado (TFG)", ("scholarship", "grado")),
        ("Redes de Investigación 2026", ("other", None)),
    ],
)
def test_classify(title, expected):
    assert classify(title) == expected


def test_relevance_filter():
    assert is_relevant("Ayudas Joan Oró para la contratación de personal investigador predoctoral en formación")
    assert is_relevant("Dos becas de iniciación a la investigación")
    assert not is_relevant("Redes de Investigación 2026")
    assert not is_relevant("CONVENIO CDRS RAMON Y CAJAL 2026")
    assert not is_relevant("Convocatoria de becas a deportistas locales para el año 2026")
    assert not is_relevant("Movilidad Erasmus+ para personal docente e investigador (PDI)")


def test_status():
    assert compute_status(date(2026, 11, 10), date(2026, 12, 10), TODAY) == "open"
    assert compute_status(date(2026, 12, 1), date(2026, 12, 20), TODAY) == "upcoming"
    assert compute_status(date(2026, 10, 1), date(2026, 11, 20), TODAY) == "closed"
    assert compute_status(None, None, TODAY, fallback="closed") == "closed"
    assert compute_status(None, None, TODAY) == "open"


def test_record_validation():
    with pytest.raises(ValueError):
        OpportunityRecord(title="x", url="https://a", source="aei", source_url="https://a", type="beca")
    with pytest.raises(ValueError):
        OpportunityRecord(title=" ", url="https://a", source="aei", source_url="https://a")


# --- AEI -------------------------------------------------------------------------------------------------------


def test_aei_listing():
    items = aei.parse_listing(fixture("aei/listado.html"))
    assert len(items) == 10
    assert aei.has_next(fixture("aei/listado.html"))
    by_title = {t: (u, s) for u, t, s in items}
    url, status = by_title["Ayudas para contratos Ramón y Cajal (RYC) 2026"]
    assert url == "https://www.aei.gob.es/convocatorias/buscador-convocatorias/ayudas-contratos-ramon-cajal-ryc-2026"
    assert status == "open"
    relevant = [t for _, t, _ in items if is_relevant(t)]
    assert "Redes de Investigación 2026" not in relevant
    assert any("FPU" in t for t in relevant)


def test_aei_detail_and_record():
    detail = aei.parse_detail(fixture("aei/ryc.html"))
    assert detail["start"] == date(2026, 11, 10)
    assert detail["deadline"] == date(2026, 12, 10)
    assert detail["description"].startswith("La finalidad de estas ayudas")
    rec = aei.to_record(
        "https://www.aei.gob.es/x", "Ayudas para contratos Ramón y Cajal (RYC) 2026", "open", detail, TODAY
    )
    assert (rec.type, rec.level, rec.status, rec.source) == ("postdoc", "postdoc", "open", "aei")
    assert rec.organization == "Agencia Estatal de Investigación"


def test_aei_detail_with_several_periods():
    detail = aei.parse_detail(fixture("aei/fpu.html"))
    assert (detail["start"], detail["deadline"]) == (date(2026, 10, 20), date(2026, 11, 20))
    rec = aei.to_record(
        "https://www.aei.gob.es/fpu",
        "Ayudas para la Formación de Profesorado Universitario (FPU) 2026",
        "closed",
        detail,
        TODAY,
    )
    assert (rec.type, rec.status) == ("phd", "closed")


def test_aei_fetch_with_mock_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/buscador-convocatorias"):
            return httpx.Response(200, text=fixture("aei/listado.html"))
        return httpx.Response(200, text=fixture("aei/ryc.html"))

    client = httpx.Client(transport=httpx.MockTransport(handler))
    records = aei.fetch(pages=1, limit=3, delay=0, client=client)
    assert len(records) == 3
    assert all(r.source == "aei" and r.url.startswith("https://www.aei.gob.es/") for r in records)


# --- BDNS ------------------------------------------------------------------------------------------------------


def test_bdns_record_from_detail():
    detail = json.loads(fixture("bdns/convocatoria.json"))
    rec = bdns.to_record(detail, TODAY)
    assert rec.url == "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/943723"
    assert rec.source == "bdns"
    assert (rec.type, rec.level) == ("phd", "doctorado")
    assert rec.deadline == date(2026, 12, 18)
    assert rec.status == "open"
    assert rec.location == "Cataluña"
    assert "AGAUR" in rec.organization.upper()


def test_bdns_keep_filters_search_results():
    items = json.loads(fixture("bdns/busqueda.json"))["content"]
    kept = [i["numeroConvocatoria"] for i in items if bdns.keep(i)]
    assert "943723" in kept  # Joan Oró predoctorales
    assert "936242" not in kept  # transferencia a universidades, no es para personas
    assert (
        bdns.keep({"descripcion": "Contratos Juan de la Cierva", "nivel3": "AGENCIA ESTATAL DE INVESTIGACIÓN"}) is False
    )  # se deja al conector aei


def test_bdns_fetch_with_mock_transport():
    search = json.loads(fixture("bdns/busqueda.json"))
    detail = json.loads(fixture("bdns/convocatoria.json"))

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/busqueda"):
            return httpx.Response(200, json=search if request.url.params["page"] == "0" else {"content": []})
        return httpx.Response(200, json={**detail, "codigoBDNS": request.url.params["numConv"]})

    client = bdns.Bdns(httpx.Client(transport=httpx.MockTransport(handler)), delay=0)
    records = bdns.fetch(days=60, bdns=client, today=TODAY)
    assert records and len({r.url for r in records}) == len(records)
    assert all(r.source == "bdns" for r in records)


# --- carga -----------------------------------------------------------------------------------------------------


def test_dedupe_by_source_and_url():
    a = OpportunityRecord(title="A", url="https://x/1", source="aei", source_url="https://x/1")
    b = OpportunityRecord(title="B", url="https://x/1", source="aei", source_url="https://x/1")
    c = OpportunityRecord(title="C", url="https://x/1", source="bdns", source_url="https://x/1")
    assert [r.title for r in dedupe([a, b, c])] == ["B", "C"]


@pytest.mark.db
def test_upsert_is_idempotent(seeded_db):
    detail = json.loads(fixture("bdns/convocatoria.json"))
    records = [
        bdns.to_record(detail, TODAY),
        aei.to_record(
            "https://www.aei.gob.es/ryc",
            "Ayudas para contratos Ramón y Cajal (RYC) 2026",
            "open",
            aei.parse_detail(fixture("aei/ryc.html")),
            TODAY,
        ),
    ]
    assert upsert(seeded_db, records) == 2
    records[0].status = "closed"
    assert upsert(seeded_db, records) == 2
    with psycopg.connect(seeded_db) as conn:
        rows = conn.execute("SELECT source, status FROM opportunity WHERE source IN ('aei','bdns') ORDER BY source")
        assert rows.fetchall() == [("aei", "open"), ("bdns", "closed")]
        n = conn.execute("SELECT count(*) FROM source_record WHERE entity_type = 'opportunity'").fetchone()[0]
        assert n == 2
