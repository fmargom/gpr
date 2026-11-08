"""Benchmark y métricas (SCRUM-75, SCRUM-76)."""

from __future__ import annotations

import csv
from pathlib import Path

import psycopg
import pytest

from evaluation.metrics import max_precision_at_k, precision_at_k, reciprocal_rank
from evaluation.run import evaluate, lexical_searcher, load_benchmark

ROOT = Path(__file__).resolve().parents[1]


def test_precision_at_k():
    ranked = ["a", "x", "b", "y", "z"]
    assert precision_at_k(ranked, {"a", "b"}, 5) == 0.4
    assert precision_at_k(ranked, {"a", "b"}, 1) == 1.0
    assert precision_at_k(["a"], {"a"}, 10) == 0.1  # huecos cuentan como fallos
    with pytest.raises(ValueError):
        precision_at_k(ranked, {"a"}, 0)


def test_reciprocal_rank_and_ceiling():
    assert reciprocal_rank(["x", "y", "a"], {"a"}) == pytest.approx(1 / 3)
    assert reciprocal_rank(["x"], {"a"}) == 0.0
    assert max_precision_at_k(2, 5) == 0.4
    assert max_precision_at_k(8, 5) == 1.0


def test_benchmark_is_well_formed_and_matches_dataset():
    bench = load_benchmark()
    assert len(bench["queries"]) == 8
    with (ROOT / "data" / "dataset" / bench["dataset"] / "groups.csv").open(encoding="utf-8") as fh:
        known = {(r["university_code"], r["external_id"]) for r in csv.DictReader(fh)}
    for q in bench["queries"]:
        assert q["query"].strip() and q["relevant"], q["id"]
        for r in q["relevant"]:
            assert (r["university_code"], r["external_id"]) in known, (q["id"], r["external_id"])
            assert r["why"].strip()


def test_evaluate_with_fake_searcher():
    def q(qid, text, ext, grade):
        rel = [{"university_code": "U", "external_id": ext, "grade": grade}]
        return {"id": qid, "topic": "t", "query": text, "relevant": rel}

    bench = {"queries": [q("A", "q1", "1", 2), q("B", "q2", "2", 1)]}
    rankings = {"q1": [("U", "1")], "q2": [("U", "9"), ("U", "2")]}
    res = evaluate(bench, lambda q: rankings[q])
    lenient = res["thresholds"][1]
    assert lenient["mean"]["mrr"] == pytest.approx((1 + 0.5) / 2)
    assert lenient["mean"]["p@5"] == pytest.approx((0.2 + 0.2) / 2)
    strict = res["thresholds"][2]
    assert strict["n_queries"] == 1  # B no tiene juicios de grado 2
    assert strict["mean"]["mrr"] == 1.0


@pytest.mark.db
def test_lexical_searcher_returns_stable_keys(seeded_db):
    with psycopg.connect(seeded_db) as conn:
        ranked = lexical_searcher(conn)("agua")
    assert ranked and all(len(k) == 2 and isinstance(k[1], str) for k in ranked)
