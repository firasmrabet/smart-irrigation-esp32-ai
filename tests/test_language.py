import asyncio, json
import pytest, httpx
from backend.language import extract


@pytest.mark.parametrize(
    "invalid",
    [
        {"intent": "water", "zone": 5, "duration": 3},
        {"intent": "water", "zone": 1, "duration": 100},
        {"intent": "shell", "zone": 1},
    ],
)
def test_llm_schema_fail_closed(monkeypatch, invalid):
    monkeypatch.setenv("CHAT_PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_API_KEY", "fake")

    async def fake(self, *a, **kw):
        return httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.com"),
            json={"choices": [{"message": {"content": json.dumps(invalid)}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    parsed, engine = asyncio.run(extract("Bonjour"))
    assert engine == "fallback-rules"
    assert parsed["intent"] == "help"


def test_valid_llm(monkeypatch):
    monkeypatch.setenv("CHAT_PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_API_KEY", "fake")

    async def fake(self, *a, **kw):
        return httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.com"),
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"intent":"water","zone":1,"duration":3,"conditional":true}'
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    parsed, engine = asyncio.run(extract("Une formulation tunisienne libre"))
    assert engine == "llm-validated"
    assert parsed["zone"] == 1


def test_stop_local(monkeypatch):
    monkeypatch.setenv("CHAT_PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_API_KEY", "fake")

    async def fail(*a, **kw):
        raise AssertionError("Stop must not call model")

    monkeypatch.setattr(httpx.AsyncClient, "post", fail)
    assert asyncio.run(extract("stop"))[0]["intent"] == "stop"
