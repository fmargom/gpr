"""Métricas de ranking para el benchmark (SCRUM-76). Funciones puras sobre listas de claves de grupo."""

from __future__ import annotations

import math
from collections.abc import Hashable, Mapping, Sequence
from statistics import mean


def precision_at_k(ranked: Sequence[Hashable], relevant: set[Hashable], k: int) -> float:
    """Fracción de los k primeros resultados que son relevantes. Si hay menos de k resultados,
    los huecos cuentan como no relevantes (el denominador es siempre k)."""
    if k <= 0:
        raise ValueError("k debe ser positivo")
    return sum(1 for r in ranked[:k] if r in relevant) / k


def reciprocal_rank(ranked: Sequence[Hashable], relevant: set[Hashable]) -> float:
    """1 / posición del primer resultado relevante (0 si no aparece ninguno)."""
    for i, r in enumerate(ranked, start=1):
        if r in relevant:
            return 1.0 / i
    return 0.0


def max_precision_at_k(n_relevant: int, k: int) -> float:
    """Techo de P@k para una consulta con n_relevant juicios positivos."""
    return min(n_relevant, k) / k


def dcg_at_k(gains: Sequence[float], k: int) -> float:
    """DCG con ganancia exponencial (2^g - 1) y descuento log2(posición + 1)."""
    return sum((2**g - 1) / math.log2(i + 1) for i, g in enumerate(gains[:k], start=1))


def ndcg_at_k(ranked: Sequence[Hashable], grades: Mapping[Hashable, int], k: int) -> float:
    """NDCG@k con relevancia graduada (SCRUM-123). `grades` da el grado (1 o 2) de cada clave relevante; las demás
    valen 0. El ideal ordena todos los juicios del benchmark de mayor a menor grado. Sin juicios positivos, 0."""
    if k <= 0:
        raise ValueError("k debe ser positivo")
    ideal = dcg_at_k(sorted((g for g in grades.values() if g > 0), reverse=True), k)
    if ideal == 0:
        return 0.0
    return dcg_at_k([grades.get(r, 0) for r in ranked], k) / ideal


def summarize(per_query: list[dict], keys: Sequence[str]) -> dict[str, float]:
    """Media de cada métrica sobre las consultas (para MRR, la media es el propio MRR)."""
    return {k: mean(q[k] for q in per_query) if per_query else 0.0 for k in keys}
