import os

os.environ["THUMPER_NO_LOOP"] = "1"
os.environ["THUMPER_MODEL"] = "baseline"

from fastapi.testclient import TestClient  # noqa: E402

from thumper.server import app, runner  # noqa: E402

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"]


def test_verify_then_sabotage_then_verify():
    client.post("/api/reset", json={})
    while len(runner.world.ledger.entries) < 2:  # run until two deliveries are recorded
        runner.world.step()
    assert client.get("/api/ledger/verify").json()["ok"] is True

    r = client.post("/api/ledger/sabotage", json={"index": 1, "amount": 1})
    assert r.status_code == 200
    result = client.get("/api/ledger/verify").json()
    assert result["ok"] is False
    assert result["tampered"] == [1]
    assert result["first_bad_index"] == 1


def test_sabotage_missing_entry_is_404():
    r = client.post("/api/ledger/sabotage", json={"index": 999, "amount": 1})
    assert r.status_code == 404


def test_thumper_on_rock_is_422_with_message():
    client.post("/api/reset", json={})
    state = client.get("/api/state").json()
    s = state["terrain"]["sietches"][0]
    r = client.post("/api/thumper", json={"x": s["x"], "y": s["y"]})
    assert r.status_code == 422
    assert "sand" in r.json()["detail"]


def test_websocket_sends_init():
    with client.websocket_connect("/ws") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "init"
        assert len(msg["risk"]) == msg["terrain"]["width"] * msg["terrain"]["height"]


def test_drought_endpoint_reallocates():
    client.post("/api/reset", json={})
    r = client.post("/api/drought", json={"factor": 0.5})
    assert r.status_code == 200
    water = client.get("/api/water").json()
    assert water["droughtFactor"] == 0.5
    assert all(t["coverage"] == water["towns"][0]["coverage"] for t in water["towns"] if t["reachable"])
    assert client.post("/api/drought", json={"factor": 0}).status_code == 422


def test_ledger_reports_detector_flags():
    client.post("/api/reset", json={})
    water = lambda: [e for e in runner.world.ledger.entries if e.kind == "water"]  # noqa: E731
    while len(water()) < 12:  # enough records of one kind for the detector to judge
        runner.world.step()
    target = next(e for e in water() if e.amount / e.loaded > 0.95)  # an honest one
    r = client.post("/api/ledger/sabotage", json={"index": target.index, "amount": 1})
    assert r.status_code == 200
    runner.world.audit()
    body = client.get("/api/ledger").json()
    assert str(target.index) in body["flags"]  # the edited record now looks like a skim too
    assert body["entries"][target.index]["loaded"] > body["entries"][target.index]["amount"]


def test_pause_and_resume():
    assert client.post("/api/pause").json() == {"paused": True}
    assert client.get("/api/state").json()["paused"] is True
    assert client.post("/api/resume").json() == {"paused": False}
    assert client.get("/api/state").json()["paused"] is False


def test_switch_risk_model():
    client.post("/api/reset", json={})
    models = client.get("/api/state").json()["models"]
    assert "rule" in models
    r = client.post("/api/model", json={"name": "rule"})
    assert r.status_code == 200 and r.json()["modelKey"] == "rule"
    assert client.post("/api/model", json={"name": "nope"}).status_code == 422
    if "ml" in models:
        assert client.post("/api/model", json={"name": "ml"}).json()["modelKey"] == "ml"
