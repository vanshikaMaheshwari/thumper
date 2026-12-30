import math

import numpy as np
import pytest

from thumper.pathing.astar import astar, path_cost
from thumper.pathing.dstar_lite import DStarLite


def random_map(seed, w=30, h=20, wall=0.2):
    rng = np.random.default_rng(seed)
    passable = rng.random((h, w)) > wall
    cost = rng.random((h, w)) * 5
    return rng, passable, cost


def free_tile(rng, passable):
    ys, xs = np.nonzero(passable)
    i = rng.integers(len(xs))
    return (int(xs[i]), int(ys[i]))


def cost_of(path, cost):
    return path_cost(path, risk=cost, lam=1.0) if path else math.inf


@pytest.mark.parametrize("seed", range(12))
def test_first_plan_is_as_cheap_as_astar(seed):
    rng, passable, cost = random_map(seed)
    start, goal = free_tile(rng, passable), free_tile(rng, passable)
    ds = DStarLite(passable, start, goal, cost)
    ds.compute()
    want = astar(start, goal, passable, risk=cost, lam=1.0)
    got = ds.path()
    if want is None:
        assert got is None
    else:
        assert got[0] == start and got[-1] == goal
        assert cost_of(got, cost) == pytest.approx(cost_of(want, cost))


@pytest.mark.parametrize("seed", range(8))
def test_repairs_stay_optimal_as_costs_change_and_the_start_moves(seed):
    rng, passable, cost = random_map(seed, wall=0.1)
    start, goal = free_tile(rng, passable), free_tile(rng, passable)
    ds = DStarLite(passable, start, goal, cost)
    ds.compute()
    for _ in range(15):
        path = ds.path()
        if path is None or len(path) < 2:
            break
        start = path[1]  # the convoy moves one tile
        cx, cy = start
        cost = cost.copy()  # a risk patch flares up or dies down near it
        ys, xs = slice(max(0, cy - 3), cy + 4), slice(max(0, cx - 3), cx + 4)
        cost[ys, xs] = rng.random(cost[ys, xs].shape) * 20
        ds.update(start, cost)
        ds.compute()
        want = astar(start, goal, passable, risk=cost, lam=1.0)
        assert cost_of(ds.path(), cost) == pytest.approx(cost_of(want, cost))


def test_repairs_do_less_work_than_replanning_from_scratch():
    rng, passable, cost = random_map(3, w=60, h=40, wall=0.1)
    start, goal = (1, 1), (58, 38)
    passable[1, 1] = passable[38, 58] = True
    ds = DStarLite(passable, start, goal, cost)
    ds.compute()
    first = ds.expanded
    astar_work = 0
    for _ in range(20):
        start = ds.path()[1]
        cx, cy = start
        cost = cost.copy()
        cost[max(0, cy - 2): cy + 3, max(0, cx - 2): cx + 3] += 3.0  # danger right by the convoy
        ds.update(start, cost)
        ds.compute()
        stats: dict = {}
        astar(start, goal, passable, risk=cost, lam=1.0, stats=stats)
        astar_work += stats["expanded"]
    repairs = ds.expanded - first
    assert repairs < astar_work / 2


def test_small_changes_below_eps_are_ignored():
    _, passable, cost = random_map(1, wall=0.0)
    ds = DStarLite(passable, (0, 0), (29, 19), cost)
    ds.compute()
    assert ds.update((0, 0), cost + 0.01, eps=0.05) == 0
    assert ds.update((0, 0), cost + 0.1, eps=0.05) == passable.size


def test_unreachable_goal_and_trivial_route():
    passable = np.ones((5, 5), dtype=bool)
    passable[:, 2] = False  # a wall splits the map
    cost = np.zeros((5, 5))
    ds = DStarLite(passable, (0, 0), (4, 4), cost)
    ds.compute()
    assert ds.path() is None
    same = DStarLite(passable, (1, 1), (1, 1), cost)
    same.compute()
    assert same.path() == [(1, 1)]


def test_rejects_negative_costs():
    with pytest.raises(ValueError):
        DStarLite(np.ones((3, 3), bool), (0, 0), (2, 2), -np.ones((3, 3)))
