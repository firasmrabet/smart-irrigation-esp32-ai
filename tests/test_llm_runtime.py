import importlib, json
import httpx, pytest
from fastapi.testclient import TestClient
from backend import llm_runtime as rt


@pytest.fixture
def protected(tmp_path, monkeypatch):
    monkeypatch.setenv("DEVICE_MODE", "simulation")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "llm.sqlite3"))
    monkeypatch.setenv("OPERATOR_TOKEN", "operator-test-secret-1234")
    monkeypatch.setenv("CHAT_PROVIDER", "rules")
    monkeypatch.setattr(rt, "_runtime", None)
    monkeypatch.setattr(rt, "_verified", False)
    import backend.main as m

    importlib.reload(m)
    with TestClient(m.app) as c:
        yield c, {"Authorization": "Bearer operator-test-secret-1234"}


@pytest.fixture
def fake_groq(monkeypatch):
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


def test_requires_auth(protected):
    c, h = protected
    assert (
        c.post("/api/llm/configure", json={"api_key": "gsk_" + "x" * 40}).status_code
        == 401
    )


def test_key_never_returned(protected, fake_groq):
    c, h = protected
    key = "gsk_" + "x" * 40
    r = c.post("/api/llm/configure", headers=h, json={"api_key": key})
    assert r.status_code == 200
    assert r.json()["verified"]
    assert key not in r.text
    assert c.get("/api/health").json()["chat_engine"] == "llm-with-fallback"
    assert key not in c.get("/api/llm/status", headers=h).text
    assert key not in c.get("/api/events", headers=h).text
    c.post("/api/llm/disconnect", headers=h, json={})
    assert not c.get("/api/llm/status", headers=h).json()["configured"]


def test_validation_does_not_echo_input(protected):
    c, h = protected
    key = "gsk_" + "x" * 40
    r = c.post(
        "/api/llm/configure", headers=h, json={"api_key": key, "model": {"secret": key}}
    )
    assert r.status_code == 422
    assert key not in r.text


def test_invalid_key_not_stored(protected):
    c, h = protected
    assert (
        c.post("/api/llm/configure", headers=h, json={"api_key": "bad"}).status_code
        == 400
    )
    assert not rt.status()["configured"]


def test_quota_error_sanitized(protected, monkeypatch):
    c, h = protected

    async def fake(self, *a, **kw):
        return httpx.Response(
            429,
            request=httpx.Request("POST", rt.GROQ_URL),
            text="secret body must never appear",
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    r = c.post("/api/llm/configure", headers=h, json={"api_key": "gsk_" + "x" * 40})
    assert r.status_code == 400
    assert "Quota" in r.json()["detail"]
    assert "secret body" not in r.text
    assert not rt.status()["configured"]


def test_key_pasted_in_chat_not_logged(protected):
    c, h = protected
    key = "gsk_" + "y" * 40
    r = c.post("/api/chat", headers=h, json={"message": key})
    assert r.status_code == 200
    assert key not in r.text
    assert key not in c.get("/api/events", headers=h).text
