import numpy as np

from thumper import config
from thumper.predict.model import BaselineRiskModel
from thumper.sim.terrain import generate_terrain, reachable_from
from thumper.sim.world import World


def make_world(seed=7):
    return World(seed=seed, model=BaselineRiskModel())


def test_terrain_shape_and_connectivity():
    t = generate_terrain(7)
    assert t.sand_depth.shape == (40, 60)
    reach = reachable_from(t.blocked, t.sietches[0].pos)
    for site in t.sietches + t.fields:
        assert reach[site.y, site.x]
    assert len(t.fields) == config.FIELD_COUNT
    assert not t.rock[t.fields[0].y, t.fields[0].x]


def test_terrain_is_deterministic():
    a, b = generate_terrain(3), generate_terrain(3)
    assert np.array_equal(a.blocked, b.blocked)
    assert np.allclose(a.spice, b.spice)


def test_convoys_start_with_routes_and_move():
    w = make_world()
    assert all(len(c.path) > 5 for c in w.convoys)
    start = [c.pos for c in w.convoys]
    for _ in range(6):
        w.step()
    assert any(c.pos != s for c, s in zip(w.convoys, start))


def test_risk_is_zero_on_rock_and_in_range():
    w = make_world()
    w.step()
    assert w.risk.min() >= 0 and w.risk.max() <= 1
    assert np.all(w.risk[w.terrain.rock] == 0)


def test_thumper_raises_risk_and_convoy_reroutes():
    w = make_world()
    for _ in range(4):
        w.step()
    convoy = max(w.convoys, key=lambda c: len(c.remaining))
    # drop it on the first sand tile a third of the way along the convoy's route
    target = next(p for p in convoy.remaining[len(convoy.remaining) // 3 :] if w.terrain.is_sand(*p))
    before = float(w.risk[target[1], target[0]])
    reroutes = convoy.reroutes
    w.drop_thumper(*target)
    assert float(w.risk[target[1], target[0]]) > before + 0.3
    assert convoy.reroutes == reroutes + 1
    assert target not in convoy.remaining


def test_thumper_on_rock_is_refused():
    w = make_world()
    x, y = w.terrain.sietches[0].pos
    try:
        w.drop_thumper(x, y)
    except ValueError as e:
        assert "sand" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_world_runs_many_ticks_without_errors():
    w = make_world(seed=11)
    for _ in range(300):
        w.step()
    assert w.tick == 300
    assert w.ledger.verify().ok


def test_divergence_ignores_one_tile_wiggles():
    from thumper.sim.world import divergence

    old = [(x, 5) for x in range(10)]
    wiggle = [(x, 6 if x == 4 else 5) for x in range(10)]
    detour = [(x, 5) for x in range(3)] + [(3, y) for y in range(6, 12)] + [(x, 11) for x in range(4, 10)]
    assert divergence(old, wiggle) == 0
    assert divergence(old, detour) > 2


def test_no_rapid_repeat_reroutes_without_danger():
    from thumper import config

    w = make_world()
    for _ in range(4):
        w.step()
    convoy = max(w.convoys, key=lambda c: len(c.remaining))
    target = next(p for p in convoy.remaining[len(convoy.remaining) // 3 :] if w.terrain.is_sand(*p))
    w.drop_thumper(*target)
    after_drop = convoy.reroutes
    for _ in range(config.REROUTE_COOLDOWN - 1):
        # Judge danger on the route the convoy was on when it decided, with the fresh risk
        # (after a dodge, the danger is by definition no longer on the new route).
        ahead = convoy.remaining[: config.DANGER_LOOKAHEAD + 1]
        w.step()
        if max(float(w.risk[y, x]) for x, y in ahead) < config.DANGER_RISK:
            assert convoy.reroutes == after_drop
        else:
            after_drop = convoy.reroutes  # a real danger override is allowed


def test_world_publishes_a_ledger_fingerprint_each_day():
    w = make_world(seed=11)
    for _ in range(2 * config.DAY_TICKS):
        w.step()
    assert len(w.ledger.entries) > 0
    days = [fp.day for fp in w.ledger.published]
    assert days and days == sorted(set(days)) and days[-1] <= 2
    assert w.tick_message()["published"]["hash"] == w.ledger.published[-1].hash
    assert w.ledger.verify().ok
