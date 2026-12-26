"""Spice assignment: which harvester should work which field?

Each pairing of a convoy with a field is priced as EXPECTED SPICE PER TICK:

    expected kg per tick = cargo x P(survive) / (trip time + P(lost) x time to relaunch)

A rich field far away, or one whose route crosses predicted worm risk, can be worth less
than a poorer field close by. The fleet plan is then a linear assignment problem: give
every convoy one field, at most FIELD_CAPACITY convoys per field, maximising the total.
A second convoy at the same field is discounted by FIELD_CROWDING: it shares the route and
doubles the vibration there. Each field is split into "slots" (first, second, ...) with
falling value, and SciPy's Hungarian solver finds the exact best plan.

The baseline it is compared against is a naive dispatcher: send each convoy to the field
closest to it and ignore worm risk.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import linear_sum_assignment

UNREACHABLE = -1.0  # value marking a pairing that has no route


def survival(exposure: float) -> float:
    """Chance of finishing a trip, given its accumulated hazard (constant-hazard model)."""
    return math.exp(-max(0.0, exposure))


def expected_rate(cargo: float, trip_ticks: float, exposure: float, relaunch_ticks: float) -> float:
    """Expected kg delivered per tick for repeating this trip forever."""
    p_ok = survival(exposure)
    return cargo * p_ok / (trip_ticks + (1 - p_ok) * relaunch_ticks)


def assign_fields(
    values: np.ndarray, capacity: list[int], crowding: float = 0.0, taken: list[int] | None = None
) -> list[int]:
    """Best plan: values[c, f] is convoy c's expected rate at field f (UNREACHABLE if no
    route); capacity[f] is how many more convoys field f can take; taken[f] how many are
    already working it. Returns a field index per convoy, or -1 where a convoy gets nothing."""
    n_convoys, n_fields = values.shape
    taken = taken or [0] * n_fields
    slots, factors = [], []
    for f in range(n_fields):
        for k in range(max(0, capacity[f])):
            slots.append(f)
            factors.append((1 - crowding) ** (taken[f] + k))
    plan = [-1] * n_convoys
    if not slots or not n_convoys:
        return plan
    matrix = values[:, slots] * np.array(factors)
    # Unreachable pairings get a huge penalty so the solver never picks them if it can avoid it.
    matrix = np.where(matrix < 0, -1e9, matrix)
    rows, cols = linear_sum_assignment(matrix, maximize=True)
    for r, c in zip(rows, cols):
        if values[r, slots[c]] >= 0:
            plan[r] = slots[c]
    return plan


def nearest_fields(distances: np.ndarray) -> list[int]:
    """The naive baseline: every convoy goes to the closest field it can reach, ignoring
    worm risk and how many other convoys are already there."""
    plan = []
    for row in distances:
        reachable = np.where(np.isfinite(row))[0]
        plan.append(int(reachable[np.argmin(row[reachable])]) if reachable.size else -1)
    return plan


def plan_value(values: np.ndarray, plan: list[int], crowding: float = 0.0, taken: list[int] | None = None) -> float:
    """Total expected rate of a plan, with the same crowding discount the solver uses."""
    total = 0.0
    for f in sorted(set(plan) - {-1}):
        here = sorted((values[c, f] for c, g in enumerate(plan) if g == f and values[c, f] >= 0), reverse=True)
        start = taken[f] if taken else 0
        total += sum(v * (1 - crowding) ** (start + k) for k, v in enumerate(here))
    return float(total)
