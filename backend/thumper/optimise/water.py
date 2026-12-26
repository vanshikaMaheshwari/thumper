"""Fair water allocation in a crisis: lexicographic max-min fairness via linear programming.

Each sietch i needs need_i litres and can receive at most capacity_i (a damaged pipeline
caps it). We maximise the smallest share x_i / need_i; then, holding the worst-off
sietches at that share, we maximise the next-smallest, and so on. This is exactly
"help the worst-off first, then don't waste what's left".
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

EPS = 1e-6


@dataclass
class Sietch:
    name: str
    need: float  # litres per day to stay healthy
    capacity: float  # most the pipeline can deliver per day


def _max_common_share(free: list[int], fixed: dict[int, float], sietches: list[Sietch], supply: float) -> float:
    """Largest t such that every free sietch gets >= t * need (fixed ones keep their share)."""
    n = len(sietches)
    # variables: x_0..x_{n-1}, t
    c = np.zeros(n + 1)
    c[-1] = -1.0  # maximise t
    a_ub, b_ub = [], []
    row = np.zeros(n + 1)
    row[:n] = 1.0
    a_ub.append(row)
    b_ub.append(supply)
    for i in free:
        row = np.zeros(n + 1)
        row[i] = -1.0
        row[-1] = sietches[i].need
        a_ub.append(row)  # t*need_i - x_i <= 0
        b_ub.append(0.0)
    bounds = []
    for i, s in enumerate(sietches):
        cap = min(s.need, s.capacity)
        lo = fixed[i] * s.need if i in fixed else 0.0
        bounds.append((min(lo, cap), cap))
    bounds.append((0.0, 1.0))
    res = linprog(c, A_ub=np.array(a_ub), b_ub=np.array(b_ub), bounds=bounds, method="highs")
    return float(res.x[-1]) if res.success else 0.0


def _can_exceed(i: int, t: float, free: list[int], fixed: dict[int, float], sietches: list[Sietch], supply: float) -> bool:
    """Can sietch i get more than t while every other free sietch keeps >= t?"""
    n = len(sietches)
    c = np.zeros(n)
    c[i] = -1.0 / sietches[i].need
    bounds = []
    for j, s in enumerate(sietches):
        cap = min(s.need, s.capacity)
        if j in fixed:
            lo = fixed[j] * s.need
        elif j in free:
            lo = t * s.need
        else:
            lo = 0.0
        bounds.append((min(lo, cap), cap))
    res = linprog(c, A_ub=np.ones((1, n)), b_ub=[supply], bounds=bounds, method="highs")
    return bool(res.success and -res.fun > t + EPS)


def max_min_allocate(supply: float, sietches: list[Sietch]) -> dict[str, float]:
    """Lexicographic max-min fair allocation. Returns litres per sietch name."""
    if not sietches:
        return {}
    fixed: dict[int, float] = {}
    free = list(range(len(sietches)))
    while free:
        t = _max_common_share(free, fixed, sietches, supply)
        stuck = [i for i in free if not _can_exceed(i, t, free, fixed, sietches, supply)]
        if not stuck:  # numerical safety: fix everyone at t
            stuck = list(free)
        for i in stuck:
            fixed[i] = t
        free = [i for i in free if i not in stuck]
    return {s.name: round(min(fixed[i] * s.need, s.capacity), 1) for i, s in enumerate(sietches)}


def first_come_allocate(supply: float, sietches: list[Sietch]) -> dict[str, float]:
    """Naive baseline: serve sietches in list order until the water runs out."""
    out, left = {}, supply
    for s in sietches:
        give = min(s.need, s.capacity, left)
        out[s.name] = round(give, 1)
        left -= give
    return out


def worst_share(allocation: dict[str, float], sietches: list[Sietch]) -> float:
    return min(allocation[s.name] / s.need for s in sietches)


def allocate_reachable(supply: float, sietches: list[Sietch], reachable: set[str]) -> dict[str, float]:
    """Max-min allocation over the towns a tanker can reach safely; cut-off towns get 0 today."""
    live = [s for s in sietches if s.name in reachable]
    alloc = max_min_allocate(supply, live) if live else {}
    return {s.name: alloc.get(s.name, 0.0) for s in sietches}
