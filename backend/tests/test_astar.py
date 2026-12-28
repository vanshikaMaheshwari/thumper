import math

import numpy as np

from thumper.pathing.astar import SQRT2, astar, octile, path_cost


def open_grid(w=10, h=8):
    return np.ones((h, w), dtype=bool)


def test_straight_line_on_open_grid():
    path = astar((0, 0), (5, 0), open_grid())
    assert path[0] == (0, 0) and path[-1] == (5, 0)
    assert len(path) == 6


def test_diagonal_cost_is_octile():
    path = astar((0, 0), (4, 4), open_grid())
    assert math.isclose(path_cost(path), 4 * SQRT2)
    assert math.isclose(octile((0, 0), (4, 4)), 4 * SQRT2)


def test_goes_around_wall():
    grid = open_grid()
    grid[0:7, 4] = False  # wall with a gap at the bottom row
    path = astar((0, 0), (8, 0), grid)
    assert path is not None
    assert all(grid[y, x] for x, y in path)
    assert (4, 7) in path


def test_no_corner_cutting_between_blocks():
    grid = open_grid(3, 3)
    grid[0, 1] = False
    grid[1, 0] = False
    assert astar((0, 0), (1, 1), grid) is None


def test_unreachable_returns_none():
    grid = open_grid()
    grid[:, 5] = False
    assert astar((0, 0), (9, 0), grid) is None


def test_blocked_start_or_goal_returns_none():
    grid = open_grid()
    grid[0, 0] = False
    assert astar((0, 0), (3, 3), grid) is None
    assert astar((3, 3), (0, 0), grid) is None


def test_avoids_high_risk_blob_when_lambda_is_high():
    grid = open_grid(21, 11)
    risk = np.zeros(grid.shape)
    risk[3:8, 8:13] = 1.0  # danger right on the straight line y=5
    straight = astar((0, 5), (20, 5), grid, risk, lam=0.0)
    careful = astar((0, 5), (20, 5), grid, risk, lam=10.0)
    assert any(risk[y, x] > 0 for x, y in straight)
    assert all(risk[y, x] == 0 for x, y in careful)


def test_result_is_optimal_under_risk_cost():
    rng = np.random.default_rng(0)
    grid = rng.random((12, 12)) > 0.15
    grid[0, 0] = grid[11, 11] = True
    risk = rng.random(grid.shape)
    vib = rng.random(grid.shape)
    best = astar((0, 0), (11, 11), grid, risk, vib, lam=3.0, mu=1.0)
    assert best is not None
    # Compare with brute-force Dijkstra.
    import heapq

    dist = {(0, 0): 0.0}
    heap = [(0.0, (0, 0))]
    while heap:
        d, (x, y) = heapq.heappop(heap)
        if d > dist[(x, y)]:
            continue
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nx, ny = x + dx, y + dy
                if (dx or dy) and 0 <= nx < 12 and 0 <= ny < 12 and grid[ny, nx]:
                    if dx and dy and not (grid[y, nx] and grid[ny, x]):
                        continue
                    nd = d + (SQRT2 if dx and dy else 1) + 3 * risk[ny, nx] + vib[ny, nx]
                    if nd < dist.get((nx, ny), math.inf):
                        dist[(nx, ny)] = nd
                        heapq.heappush(heap, (nd, (nx, ny)))
    assert math.isclose(path_cost(best, risk, vib, 3.0, 1.0), dist[(11, 11)])


def test_arrival_time_pricing_discounts_far_forecast_spikes():
    """A forecast spike far down the route matters less than the same spike right ahead."""
    import numpy as np

    from thumper.pathing.astar import arrival_weights, path_cost

    path = [(x, 0) for x in range(30)]
    usual = np.zeros((1, 30))
    near, far = np.zeros((1, 30)), np.zeros((1, 30))
    near[0, 2] = 1.0
    far[0, 25] = 1.0
    w = arrival_weights(100, 2, 15)
    assert w[0] == 1.0 and w[25] < 0.05
    assert path_cost(path, far, None, 10, 0, usual, w) < path_cost(path, near, None, 10, 0, usual, w)
    # without arrival weighting both spikes cost the same
    assert path_cost(path, far, None, 10, 0) == path_cost(path, near, None, 10, 0)
