"""Tests de publicaciones OpenAlex (SCRUM-104): casamiento, parseo, CSV y carga idempotente. Sin red."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime

import httpx
import psycopg
import pytest

from pipeline import enrich_openalex as oa
from pipeline.load import load as load_dataset
from pipeline.load_publications import load as load_publications
from tests.conftest import FIXTURES
from tests.test_pipeline_db import dataset  # noqa: F401  (fixture reutilizado)

NOW = datetime(2026, 11, 21, tzinfo=UTC)


def _fx(name: str) -> dict:
    return json.loads((FIXTURES / "openalex" / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("researcher", "candidate", "ok"),
    [
        ("bergel sainz de baranda, yolanda", "Yolanda Bergel Sáinz de Baranda", True),
        ("rubio ruiz de aguirre, lourdes", "Lourdes Rubio", True),  # solo primer apellido
        ("ciaglia, florio maria", "Florio M. Ciaglia", True),  # inicial
        ("mato pacin, ma natalia", "María Natalia Mato Pacín", True),  # Mª -> María
        ("de teran vergara, fernando", "Fernando De Terán", True),
        ("rubio ruiz de aguirre, lourdes", "Lourdes Blanco Pérez-Rubio", False),  # token ajeno
        ("maria belen munoz abella, lourdes rubio ruiz de aguirre", "María Lourdes Ramírez Torrado", False),
        ("garcia garcia, antonio", "Antonio J. García", False),  # inicial que no casa
        ("soler presas, ana", "Ana Soler", True),
    ],
)
def test_name_compatible(researcher, candidate, ok):
    assert oa.name_compatible(researcher, [candidate]) is ok


def test_name_compatible_uses_alternatives():
    assert oa.name_compatible("soler presas, ana", ["A. Soler-Presas Smith", "Ana Soler Presas"])


def test_pick_author_from_real_search_is_unique():
    r = {"university_code": "UC3M", "researcher_key": "k", "normalized_name": "rubio ruiz de aguirre, lourdes"}
    m = oa.pick_author(r, _fx("authors_lourdes_rubio.json")["results"])
    assert m and m.openalex_author_id == "A5015268258" and m.method == "name+ror"


def test_pick_author_ambiguous_is_rejected():
    r = {"university_code": "UC3M", "researcher_key": "k", "normalized_name": "rubio ruiz de aguirre, lourdes"}
    results = _fx("authors_lourdes_rubio.json")["results"]
    twin = {**results[0], "id": "https://openalex.org/A1"}
    assert oa.pick_author(r, [*results, twin]) is None


def test_pick_author_full_name_fragments_take_largest_profile():
    """SCRUM-148: UPM da «Nombre Apellido1 Apellido2»; OpenAlex parte al autor en varios perfiles."""
    r = {"university_code": "UPM", "researcher_key": "k", "normalized_name": "carlos del canizo nadal"}
    results = [
        {"id": "https://openalex.org/A1", "display_name": "Carlos del Cañizo", "works_count": 191},  # sin 2º apellido
        {"id": "https://openalex.org/A2", "display_name": "CARLOS DEL CAÑIZO NADAL", "works_count": 11},
        {"id": "https://openalex.org/A3", "display_name": "Carlos del Cañizo Nadal", "works_count": 18},
        {"id": "https://openalex.org/A4", "display_name": "Carlos Nadal", "works_count": 500},  # otra persona
    ]
    m = oa.pick_author(r, results)
    assert m and m.openalex_author_id == "A3"


def test_pick_author_two_token_name_stays_ambiguous():
    r = {"university_code": "UPM", "researcher_key": "k", "normalized_name": "ana soler"}
    results = [
        {"id": "https://openalex.org/A1", "display_name": "Ana Soler", "works_count": 5},
        {"id": "https://openalex.org/A2", "display_name": "Ana Soler", "works_count": 9},
    ]
    assert oa.pick_author(r, results) is None


def test_parse_work_and_position():
    works = _fx("works_A5009564208.json")["results"]
    p = oa.parse_work(works[1], NOW)
    assert p.openalex_id == "W4415591438"
    assert p.doi == "10.20318/cdt.2025.9904"
    assert p.year == 2025 and p.title and p.topics
    assert p.source_url == "https://api.openalex.org/works/W4415591438"
    assert oa.author_position(works[0], "A5009564208") == 4  # coautoría con autores sin id
    assert oa.author_position(works[1], "A5009564208") == 1


def _fake_client() -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/authors":
            assert "affiliations.institution.ror:https://ror.org/" in req.url.params["filter"]
            assert "api_key" not in req.url.params or req.url.params["api_key"]
            return httpx.Response(200, json=_fx("authors_lourdes_rubio.json"))
        if req.url.path == "/works":
            assert "from_publication_date:2021-01-01" in req.url.params["filter"]
            return httpx.Response(200, json=_fx("works_A5009564208.json"))
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def _mini_dataset(path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "universities.csv").write_text(
        "code,name,ror_id\nUC3M,Universidad Carlos III de Madrid,https://ror.org/03ths8210\n", encoding="utf-8"
    )
    (path / "researchers.csv").write_text(
        "university_code,researcher_key,external_id,full_name,normalized_name\n"
        'UC3M,"rubio ruiz de aguirre, lourdes",,"Rubio Ruiz de Aguirre, Lourdes","rubio ruiz de aguirre, lourdes"\n'
        'UC3M,"garcia garcia, antonio",,"García García, Antonio","garcia garcia, antonio"\n',
        encoding="utf-8",
    )
    (path / "memberships.csv").write_text(
        'university_code,group_external_id,researcher_key,role\nUC3M,uc3m-1,"rubio ruiz de aguirre, lourdes",member\n',
        encoding="utf-8",
    )
    return path


def test_enrich_writes_contract_csvs(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_MAILTO", "pipeline@example.org")
    ds = _mini_dataset(tmp_path / "ds")
    client = oa.OpenAlex(_fake_client(), delay=0)
    assert client.params == {"mailto": "pipeline@example.org"}
    m = oa.enrich(ds, client, universities={"UC3M"}, since_year=2021, now=NOW, log=lambda _: None)
    assert m["researchers"] == 2 and m["matched"] == 1 and m["match_rate"] == 0.5
    assert m["counts"]["publications"] == 2
    with (ds / "publications_group_stats.csv").open(encoding="utf-8") as fh:
        assert list(csv.DictReader(fh)) == [
            {"university_code": "UC3M", "group_external_id": "uc3m-1", "n_works": "2", "last_year": "2025"}
        ]
    with (ds / "publications.csv").open(encoding="utf-8") as fh:
        assert next(csv.reader(fh)) == oa.COLUMNS["publications"]


def test_limit(tmp_path):
    ds = _mini_dataset(tmp_path / "ds")
    m = oa.enrich(ds, oa.OpenAlex(_fake_client(), delay=0), limit=1, since_year=2021, now=NOW, log=lambda _: None)
    assert m["researchers"] == 1


@pytest.mark.db
def test_load_publications_is_idempotent(seeded_db, dataset):  # noqa: F811
    out, _ = dataset
    with (out / "memberships.csv").open(encoding="utf-8") as fh:
        mem = next(r for r in csv.DictReader(fh) if r["university_code"] == "UC3M")
    works = _fx("works_A5009564208.json")["results"]
    pubs = [oa.parse_work(w, NOW) for w in works]
    rows = {
        "publications": [p.model_dump(mode="json") for p in pubs],
        "publications_researchers": [
            {"university_code": "UC3M", "researcher_key": mem["researcher_key"], "openalex_id": p.openalex_id,
             "author_position": 1, "source_url": p.source_url, "retrieved_at": NOW.isoformat()} for p in pubs
        ],
        "publications_groups": [
            {"university_code": "UC3M", "group_external_id": mem["group_external_id"], "openalex_id": p.openalex_id,
             "source_url": p.source_url, "retrieved_at": NOW.isoformat()} for p in pubs
        ],
    }  # fmt: skip
    for kind, data in rows.items():
        with (out / f"{kind}.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=oa.COLUMNS[kind])
            w.writeheader()
            w.writerows(data)
    with psycopg.connect(seeded_db) as conn:
        load_dataset(conn, out)
        first = load_publications(conn, out)
        second = load_publications(conn, out)
        n_src = conn.execute("SELECT count(*) FROM source_record WHERE source_name = 'openalex'").fetchone()[0]
    assert first == second
    assert first["publications_researchers"]["en_dataset"] == 2
    assert n_src >= 2


# SCRUM-147: la UGR publica los nombres como 'Nombre Apellidos' (sin coma).
@pytest.mark.parametrize(
    ("researcher", "candidate", "ok"),
    [
        ("angel gil hernandez", "Ángel Gil", True),
        ("carmen lluch pla", "Carmen Lluch Plá", True),
        ("ma dolores ruiz lopez", "María Dolores Ruiz-López", True),
        ("luis f garcia del moral garrido", "Luis F. García del Moral", True),
        ("angel gil hernandez", "Ángel Gil Pérez", False),  # token ajeno
        ("angel gil hernandez", "Ángel Hernández", False),  # falta el primer apellido
    ],
)
def test_name_compatible_without_comma(researcher, candidate, ok):
    assert oa.name_compatible(researcher, [candidate]) is ok


def test_enrich_survives_openalex_outage(tmp_path, monkeypatch):
    """Con OpenAlex caído (cupo agotado) se para tras MAX_FAILURES y se escriben igualmente los CSV."""
    monkeypatch.setattr(oa.time, "sleep", lambda _s: None)
    ds = _mini_dataset(tmp_path / "ds")
    o = oa.OpenAlex(httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(429))), retries=0)
    m = oa.enrich(ds, o, since_year=2021, now=NOW, log=lambda _: None)
    assert m["complete"] is True and m["matched"] == 0  # 2 fallos < MAX_FAILURES: termina
    assert (ds / "publications.csv").exists()
    monkeypatch.setattr(oa, "MAX_FAILURES", 1)
    m = oa.enrich(ds, o, since_year=2021, now=NOW, log=lambda _: None)
    assert m["complete"] is False and "1/2" in m["aborted"]
