"""Contratos de API con stubs (SCRUM-99): /universities, /compare y /opportunities."""

from __future__ import annotations

import pytest

from tests.test_api import client_for


@pytest.fixture
def c():
    with client_for(None) as client:
        yield client


def test_universities(c):
    r = c.get("/universities")
    assert r.status_code == 200
    codes = {u["code"] for u in r.json()}
    assert {"UPV", "UV", "UC3M"} <= codes
    assert all({"city", "latitude", "image_credit", "groups"} <= set(u) for u in r.json())


def test_university_stats(c):
    r = c.get("/universities/upv/stats")
    assert r.status_code == 200
    body = r.json()
    assert set(body["kpis"]) == {"groups", "lines", "researchers", "publications", "projects"}
    assert body["top_areas"] and body["sdg"] and body["cities"] and body["group_types"]
    assert all(1 <= s["sdg"] <= 17 for s in body["sdg"])
    assert c.get("/universities/XX/stats").status_code == 404


def test_compare_universities_and_groups(c):
    r = c.get("/compare", params={"ids": "UPV,UV,UC3M"})
    assert r.status_code == 200
    assert r.json()["kind"] == "university"
    assert [i["id"] for i in r.json()["items"]] == ["UPV", "UV", "UC3M"]
    r = c.get("/compare", params={"ids": "101,202"})
    assert r.json()["kind"] == "group"
    assert r.json()["items"][0]["kpis"]["lines"] > 0


@pytest.mark.parametrize(
    ("ids", "status"),
    [("UPV", 422), ("UPV,UPV", 422), ("UPV,UV,UC3M,UPV,101", 422), ("UPV,101", 422), ("UPV,ZZ", 404), ("1,2", 404)],
)
def test_compare_errors(c, ids, status):
    assert c.get("/compare", params={"ids": ids}).status_code == status


def test_opportunities(c):
    all_ = c.get("/opportunities").json()
    assert all_["total"] == len(all_["items"]) >= 3
    assert {o["status"] for o in all_["items"]} <= {"open", "upcoming", "closed"}
    by_group = c.get("/opportunities", params={"group_id": 101}).json()["items"]
    assert by_group and all(101 in o["group_ids"] for o in by_group)
    assert by_group[0]["score"] >= by_group[-1]["score"]
    found = c.get("/opportunities", params={"q": "HIDROLOGICA"}).json()["items"]
    assert [o["id"] for o in found] == [1]
    assert c.get("/opportunities", params={"group_id": 999}).json()["total"] == 0
