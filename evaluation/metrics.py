"""Métricas de ranking para el benchmark (SCRUM-76). Funciones puras sobre listas de claves de grupo."""

from __future__ import annotations

from collections.abc import Hashable, Sequence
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


def summarize(per_query: list[dict], keys: Sequence[str]) -> dict[str, float]:
    """Media de cada métrica sobre las consultas (para MRR, la media es el propio MRR)."""
    return {k: mean(q[k] for q in per_query) if per_query else 0.0 for k in keys}
