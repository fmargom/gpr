"""Contrato de datos extensible (SCRUM-126): universidades y conectores sin tocar models.py."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from connectors.base import Connector, registry
from connectors.models import GroupRecord, known_universities
from pipeline import scrape


def _record(code: str) -> dict:
    return {
        "university_code": code,
        "external_id": "x1",
        "name": "Grupo",
        "official_url": "https://example.org/g",
        "source_url": "https://example.org/g",
        "retrieved_at": datetime(2026, 11, 21, tzinfo=UTC),
    }


def test_known_universities_come_from_csv():
    assert {"UPV", "UV", "UC3M"} <= known_universities()


def test_university_code_normalized_and_validated():
    assert GroupRecord(**_record(" uv ")).university_code == "UV"
    for bad in ("X", "TOOLONGCODE1", "U-V", "NOPE"):
        with pytest.raises(ValidationError):
            GroupRecord(**_record(bad))


def test_registry_autodiscovers_connectors():
    reg = registry()
    assert {"UPV", "UV", "UC3M"} <= set(reg)
    assert all(issubclass(cls, Connector) and cls.code == code for code, cls in reg.items())
    assert set(reg) <= known_universities()  # todo conector tiene su fila en data/universities.csv


def test_scrape_codes_follow_registry():
    assert set(scrape.CODES) == set(registry())
