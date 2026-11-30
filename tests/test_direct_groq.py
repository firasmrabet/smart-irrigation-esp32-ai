"""Direct preview credentials are isolated per browser, without manual operator login."""

import importlib, json
import httpx, pytest
from fastapi.testclient import TestClient
from backend import llm_runtime as rt


@pytest.fixture
def direct(tmp_path, monkeypatch):
    monkeypatch.setenv("DEVICE_MODE", "simulation")
    monkeypatch.setenv("DIRECT_GROQ_SETUP", "1")
    monkeypatch.setenv("OPERATOR_TOKEN", "")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "direct.sqlite3"))
    monkeypatch.setattr(rt, "_sessions", {})
    import backend.main as m

    importlib.reload(m)
    with TestClient(m.app) as c:
        yield c
    monkeypatch.setenv("DIRECT_GROQ_SETUP", "0")
    importlib.reload(m)


@pytest.fixture
def groq(monkeypatch):
    async def fake(self, *args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", rt.GROQ_URL),
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"intent":"status","zone":null,"duration":3,"conditional":false}'
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)


def test_no_manual_login(direct):
    assert direct.get("/api/state").status_code == 200
    h = direct.get("/api/health").json()
    assert h["direct_groq_setup"]
    assert not h["auth_required"]


def test_browser_session_required(direct):
    assert (
        direct.post(
            "/api/llm/configure", json={"api_key": "gsk_" + "x" * 40}
        ).status_code
        == 400
    )


def test_sessions_are_isolated(direct, groq):
    a = {"X-Smart-Irrigation-Session": "a" * 64}
    b = {"X-Smart-Irrigation-Session": "b" * 64}
    assert (
        direct.post(
            "/api/llm/configure", headers=a, json={"api_key": "gsk_" + "x" * 40}
        ).status_code
        == 200
    )
    assert direct.get("/api/llm/status", headers=a).json()["configured"]
    assert not direct.get("/api/llm/status", headers=b).json()["configured"]
    assert direct.get("/api/llm/status", headers=b).json()["can_configure"]
    assert (
        direct.post("/api/chat", headers=a, json={"message": "Température ?"}).json()[
            "engine"
        ]
        == "llm-validated"
    )
    assert (
        direct.post("/api/chat", headers=b, json={"message": "Température ?"}).json()[
            "engine"
        ]
        == "validated-intents"
    )


def test_clear_other_session_has_no_effect(direct, groq):
    a = {"X-Smart-Irrigation-Session": "a" * 64}
    b = {"X-Smart-Irrigation-Session": "b" * 64}
    direct.post("/api/llm/configure", headers=a, json={"api_key": "gsk_" + "x" * 40})
    direct.post("/api/llm/disconnect", headers=b, json={})
    assert direct.get("/api/llm/status", headers=a).json()["configured"]
    direct.post("/api/llm/disconnect", headers=a, json={})
    assert not direct.get("/api/llm/status", headers=a).json()["configured"]


def test_invalid_session_rejected(direct):
    assert (
        direct.get("/api/llm/status", headers={"X-Smart-Irrigation-Session": "short"}).status_code
        == 400
    )


def test_expired_key_removed(monkeypatch):
    monkeypatch.setattr(
        rt,
        "_sessions",
        {
            "old": {
                "touched": rt.time.monotonic() - rt.SESSION_TTL - 1,
                "config": {"key": "not-a-real-secret"},
                "verified": True,
            }
        },
    )
    rt.expire_sessions()
    assert not rt._sessions
