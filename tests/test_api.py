import importlib, os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("DEVICE_MODE", "simulation")
    monkeypatch.setenv("OPERATOR_TOKEN", "")
    monkeypatch.setenv("CHAT_PROVIDER", "rules")
    import backend.main as m

    importlib.reload(m)
    with TestClient(m.app) as c:
        yield c, m


def test_health(client):
    c, m = client
    assert c.get("/api/health").json()["mode"] == "simulation"
    assert c.get("/api/state").json()["online"]


@pytest.mark.parametrize(
    "body",
    [
        {"zone": 3, "duration": 3},
        {"zone": 1, "duration": 0},
        {"zone": 1, "duration": 100},
        {"zone": 1, "duration": 3, "bypass": True},
    ],
)
def test_schema(client, body):
    assert client[0].post("/api/water", json=body).status_code == 422


def test_chat_and_logging(client):
    c, m = client
    r = c.post("/api/chat", json={"message": "اسقي الزون الاولى 3 ثواني"})
    assert r.status_code == 200
    assert r.json()["intent"] == "water"
    assert m.ctrl.active["zone"] == 1
    assert len(c.get("/api/events").json()) >= 2


def test_conditional_skip(client):
    c, m = client
    r = c.post("/api/water", json={"zone": 2, "duration": 3, "conditional": True})
    assert not r.json()["accepted"]
    assert m.ctrl.active is None


def test_stop_rearm(client):
    c, m = client
    c.post("/api/stop")
    assert c.get("/api/state").json()["emergency"]
    assert c.post("/api/water", json={"zone": 1, "duration": 3}).status_code == 409
    assert c.post("/api/rearm").status_code == 200


def test_simulation_fault(client):
    c, m = client
    c.post("/api/simulation", json={"tank_ok": False})
    assert c.post("/api/water", json={"zone": 1, "duration": 3}).status_code == 409


def test_auth(client, monkeypatch):
    c, m = client
    monkeypatch.setattr(m, "OPERATOR_TOKEN", "very-secret-operator-token")
    assert c.get("/api/state").status_code == 401
    assert (
        c.get(
            "/api/state", headers={"Authorization": "Bearer very-secret-operator-token"}
        ).status_code
        == 200
    )


def test_hardware_disabled_in_sim(client):
    assert client[0].get("/api/device/command").status_code == 409


def test_hardware_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "hw.sqlite3"))
    monkeypatch.setenv("DEVICE_MODE", "hardware")
    monkeypatch.setenv("OPERATOR_TOKEN", "operator-secret-12345")
    monkeypatch.setenv("DEVICE_TOKEN", "device-secret-123456")
    import backend.main as m

    importlib.reload(m)
    with TestClient(m.app) as c:
        op = {"Authorization": "Bearer operator-secret-12345"}
        dev = {"X-Device-Token": "device-secret-123456"}
        assert c.get("/api/device/command").status_code == 401
        assert (
            c.post(
                "/api/water", headers=op, json={"zone": 1, "duration": 3}
            ).status_code
            == 409
        )
        telemetry = {
            "zone1": 20,
            "zone2": 70,
            "temperature": 25,
            "humidity": 60,
            "sensor1_ok": True,
            "sensor2_ok": True,
            "tank_ok": True,
            "emergency": False,
            "command_id": 0,
            "phase": "idle",
        }
        assert (
            c.post("/api/device/telemetry", headers=dev, json=telemetry).status_code
            == 200
        )
        r = c.post("/api/water", headers=op, json={"zone": 1, "duration": 3})
        assert r.status_code == 200
        cid = r.json()["command"]["id"]
        assert m.ctrl.active["phase"] == "pending"
        cmd = c.get("/api/device/command", headers=dev).json()["command"]
        assert cmd["id"] == cid
        telemetry.update(command_id=cid, phase="watering")
        c.post("/api/device/telemetry", headers=dev, json=telemetry)
        assert m.ctrl.active["phase"] == "watering"
        telemetry["phase"] = "completed"
        c.post("/api/device/telemetry", headers=dev, json=telemetry)
        assert m.ctrl.active is None
        assert m.ctrl.completed == 1
        c.post("/api/device/telemetry", headers=dev, json=telemetry)
        assert m.ctrl.completed == 1
        assert (
            c.post("/api/simulation", headers=op, json={"tank_ok": False}).status_code
            == 409
        )
    monkeypatch.setenv("DEVICE_MODE", "simulation")
    monkeypatch.setenv("OPERATOR_TOKEN", "")
    monkeypatch.setenv("DEVICE_TOKEN", "")
    importlib.reload(m)


def test_orientation_endpoint(client):
    c, m = client
    r = c.post("/api/orient", json={"zone": 2})
    assert r.status_code == 200
    assert m.ctrl.nozzle_zone == 2
    assert m.ctrl.active is None
    assert m.ctrl.used == 0


def test_orientation_blocked_during_cycle(client):
    c, m = client
    c.post("/api/water", json={"zone": 1, "duration": 3})
    assert c.post("/api/orient", json={"zone": 2}).status_code == 409


def test_unknown_chat_does_not_move(client):
    c, m = client
    c.post("/api/chat", json={"message": "Bonjour je suis Firas"})
    assert m.ctrl.latest_command is None


def test_chat_duration_rejected(client):
    c, m = client
    r = c.post("/api/chat", json={"message": "Arrose zone 1 100 secondes"})
    assert "non exécutée" in r.json()["reply"]
    assert m.ctrl.active is None
