"""Métricas ampliadas de la evaluación final (SCRUM-123): NDCG, cobertura, URLs y duplicados, con datos sintéticos."""

from __future__ import annotations

import math

import pytest

from evaluation.final import coverage_summary, render
from evaluation.metrics import dcg_at_k, ndcg_at_k
from evaluation.run import evaluate
from evaluation.urls import CACHE_TTL, UrlStatus, check_one, check_urls, valid_ratio


def test_ndcg_perfect_and_worst():
    grades = {"a": 2, "b": 1}
    assert ndcg_at_k(["a", "b", "x"], grades, 5) == pytest.approx(1.0)
    assert ndcg_at_k(["x", "y", "z"], grades, 5) == 0.0
    assert ndcg_at_k(["a"], {}, 5) == 0.0  # sin juicios
    with pytest.raises(ValueError):
        ndcg_at_k(["a"], grades, 0)


def test_ndcg_rewards_graded_order():
    grades = {"a": 2, "b": 1}
    swapped = ndcg_at_k(["b", "a"], grades, 5)
    expected = (1 + 3 / math.log2(3)) / (3 + 1 / math.log2(3))
    assert swapped == pytest.approx(expected)
    assert swapped < 1.0
    assert dcg_at_k([2, 1], 1) == 3.0  # el corte k se respeta


def test_evaluate_includes_ndcg():
    bench = {
        "queries": [
            {
                "id": "Q1",
                "topic": "t",
                "query": "q",
                "relevant": [
                    {"university_code": "U", "external_id": "1", "grade": 2},
                    {"university_code": "U", "external_id": "2", "grade": 1},
                ],
            }
        ]
    }
    res = evaluate(bench, lambda q: [("U", "2"), ("U", "1")])
    m1, m2 = res["thresholds"][1]["mean"], res["thresholds"][2]["mean"]
    assert 0 < m1["ndcg@5"] < 1
    assert m1["ndcg@10"] == pytest.approx(m1["ndcg@5"])
    assert m2["ndcg@5"] == pytest.approx(1 / math.log2(3))  # con umbral 2 solo cuenta el grupo "1"


def test_coverage_summary():
    rows = [
        {"university": "A", "groups": 10, "groups_duplicate": 1, "groups_with_lines": 9, "groups_with_researchers": 5},
        {"university": "B", "groups": 0, "groups_duplicate": 0, "groups_with_lines": 0, "groups_with_researchers": 0},
    ]
    cov = coverage_summary(rows, {"researchers": 20, "researchers_duplicate": 2, "researchers_in_groups": 15})
    assert cov["total"]["groups"] == 10
    assert cov["total"]["pct_lines"] == 0.9
    assert cov["total"]["pct_researchers"] == 0.5
    assert cov["total"]["pct_duplicate"] == 0.1
    assert cov["by_university"][1]["pct_lines"] == 0.0  # sin división por cero
    assert cov["researchers"]["pct_in_groups"] == 0.75
    assert cov["researchers"]["pct_duplicate"] == 0.1


def test_check_one_falls_back_to_get():
    calls = []

    def fetch(method, url):
        calls.append(method)
        return 405 if method == "HEAD" else 200

    assert check_one(fetch, "https://x.es/a").ok
    assert calls == ["HEAD", "GET"]

    def boom(method, url):
        raise TimeoutError

    r = check_one(boom, "https://x.es/b")
    assert not r.ok and r.error == "TimeoutError"


def test_check_urls_rate_limit_cache_and_dedup():
    clock = [1000.0]
    slept = []

    def sleep(s):
        slept.append(s)
        clock[0] += s

    def fetch(method, url):
        clock[0] += 0.1
        return 404 if url.endswith("/bad") else 200

    cache = {"https://c.es/cached": {"status": 200, "error": None, "checked_at": 999.0}}
    urls = ["https://a.es/1", "https://a.es/1", "https://a.es/bad", "https://b.es/1", "https://c.es/cached"]
    res = check_urls(urls, fetch, min_interval=1.0, cache=cache, now=lambda: clock[0], sleep=sleep)
    assert [r.url for r in res] == ["https://a.es/1", "https://a.es/bad", "https://b.es/1", "https://c.es/cached"]
    assert len(slept) == 1 and slept[0] == pytest.approx(1.0)  # solo espera entre peticiones al mismo host
    assert valid_ratio(res) == 0.75
    assert cache["https://a.es/bad"]["status"] == 404

    # Entrada caducada: se vuelve a comprobar
    cache["https://c.es/cached"]["checked_at"] = clock[0] - CACHE_TTL - 1
    check_urls(["https://c.es/cached"], fetch, cache=cache, now=lambda: clock[0], sleep=sleep)
    assert cache["https://c.es/cached"]["checked_at"] == clock[0]


def test_render_has_new_sections():
    mean = {"p@5": 0.5, "p@10": 0.3, "mrr": 0.7, "ndcg@5": 0.6, "ndcg@10": 0.62}
    row = {"id": "Q1", "p@5": 0.5, "max_p@5": 1.0, "first_relevant_rank": 1}
    systems = {
        k: {"thresholds": {1: {"mean": mean, "per_query": [row]}, 2: {"mean": mean, "per_query": [row]}}}
        for k in ("lexical", "recommender")
    }
    trace = {
        "per_query": [{"id": "Q1", "topic": "t", "duplicates": 0, "top": ["G (UPV, 80 %)"]}],
        "n": 1,
        "with_source": 1,
        "with_evidence": 1,
        "with_breakdown": 1,
        "urls": ["https://a.es"],
    }
    cov = coverage_summary(
        [{"university": "A", "groups": 4, "groups_duplicate": 0, "groups_with_lines": 4, "groups_with_researchers": 2}],
        {"researchers": 3, "researchers_duplicate": 0, "researchers_in_groups": 3},
    )
    out = render(
        {"version": "v", "dataset": "d", "queries": [{}]},
        systems,
        trace,
        [UrlStatus("https://a.es", 200), UrlStatus("https://b.es", None, "ConnectError")],
        cov,
    )
    assert "NDCG@5" in out and "0.600" in out
    assert "URLs oficiales válidas" in out and "1 de 2 (50 %)" in out
    assert "Cobertura del catálogo" in out and "2 de 4 (50 %)" in out
    assert "https://b.es (ConnectError)" in out
