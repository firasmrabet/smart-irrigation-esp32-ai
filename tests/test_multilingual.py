import asyncio, importlib, json, re
import httpx, pytest
from fastapi.testclient import TestClient
from backend.responses import detect_locale, TEXT, LOCALES
from backend.language import extract


@pytest.fixture
def station(tmp_path, monkeypatch):
    monkeypatch.setenv("DEVICE_MODE", "simulation")
    monkeypatch.setenv("DIRECT_GROQ_SETUP", "0")
    monkeypatch.setenv("OPERATOR_TOKEN", "")
    monkeypatch.setenv("CHAT_PROVIDER", "rules")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "lang.sqlite3"))
    import backend.main as m

    importlib.reload(m)
    with TestClient(m.app) as c:
        yield c, m


@pytest.mark.parametrize(
    "text,locale",
    [
        ("Quelle est la température ?", "fr"),
        ("Quel est l’état des deux zones ?", "fr"),
        ("What is the air temperature?", "en"),
        ("What is the status of both zones?", "en"),
        ("Show the soil moisture in zone 2", "en"),
        ("ما هي درجة حرارة الهواء؟", "ar"),
        ("اعرض حالة المنطقة 1", "ar"),
        ("قداش الحرارة؟", "ar-TN"),
        ("شنية حالة الزوز زونات؟", "ar-TN"),
        ("اسقيلي الزون لولة", "ar-TN"),
        ("9adech skhouna?", "aeb-Latn"),
        ("es9i zone 1 3 s ken nechfa", "aeb-Latn"),
        ("Bonjour", "fr"),
        ("Hello", "en"),
        ("باللغة العربية من فضلك", "ar"),
        ("جاوبني بالتونسي", "ar-TN"),
    ],
)
def test_detect_each_turn(text, locale):
    assert detect_locale(text, "en" if locale != "en" else "fr") == locale


def test_neutral_uses_context_only():
    assert detect_locale("zone 1", "en") == "en"
    assert detect_locale("Stop", "ar-TN") == "ar-TN"
    assert detect_locale("What is the temperature?", "ar-TN") == "en"


@pytest.mark.parametrize(
    "text,locale,fragment",
    [
        ("Quelle est la température ?", "fr", "Température de l’air"),
        ("What is the air temperature?", "en", "Air temperature"),
        ("ما هي درجة حرارة الهواء؟", "ar", "درجة حرارة الهواء"),
        ("قداش الحرارة؟", "ar-TN", "حرارة الجوّ"),
        ("9adech skhouna?", "aeb-Latn", "S5anet el jaw"),
        ("Quel est l’état des deux zones ?", "fr", "Zone 1"),
        ("Show the soil moisture in zone 2", "en", "Zone 2"),
        ("اعرض حالة المنطقة 1", "ar", "المنطقة 1"),
        ("شنية حالة الزوز زونات؟", "ar-TN", "الزون 1"),
        ("kifech zone 1?", "aeb-Latn", "El zone 1"),
    ],
)
def test_factual_readings(station, text, locale, fragment):
    c, m = station
    r = c.post("/api/chat", json={"message": text, "context_language": "fr"}).json()
    assert r["language"] == locale
    assert fragment in r["reply"]
    assert r["reply_source"] == "verified-templates"
    assert r["mode"] == "simulation"
    if r["intent"] == "temperature":
        assert "24.6" in r["reply"]
        assert r["facts"]["temperature"] == m.ctrl.temperature
    assert m.ctrl.active is None


@pytest.mark.parametrize(
    "text,locale,fragment",
    [
        ("Arrose zone 1 2 secondes", "fr", "Simulation lancée"),
        ("Water zone 1 for 2 seconds", "en", "Simulation started"),
        ("اسق المنطقة 1 لمدة 2 ثانية", "ar", "بدأت المحاكاة"),
        ("اسقيلي الزون لولة 2 ثواني", "ar-TN", "بدات المحاكاة"),
        ("es9i zone 1 2 s", "aeb-Latn", "Bdit el simulation"),
    ],
)
def test_water_response_language(station, text, locale, fragment):
    c, m = station
    r = c.post("/api/chat", json={"message": text}).json()
    assert r["language"] == locale
    assert fragment in r["reply"]
    assert m.ctrl.active["zone"] == 1
    assert m.ctrl.active["duration"] == 2


@pytest.mark.parametrize(
    "text,locale,fragment",
    [
        ("Arrose zone 1 2 secondes", "fr", "Commande non exécutée"),
        ("Water zone 1 for 2 seconds", "en", "Command not executed"),
        ("اسق المنطقة 1 لمدة 2 ثانية", "ar", "لم يُنفّذ الأمر"),
        ("اسقيلي الزون لولة 2 ثواني", "ar-TN", "الأمر ما تنفّذش"),
        ("es9i zone 1 2 s", "aeb-Latn", "El commande ma tsaretch"),
    ],
)
def test_safety_error_language(station, text, locale, fragment):
    c, m = station
    m.ctrl.tank_ok = False
    r = c.post("/api/chat", json={"message": text}).json()
    assert r["language"] == locale
    assert fragment in r["reply"]
    assert m.ctrl.active is None


def test_switching_languages_in_same_conversation(station):
    c, m = station
    previous = "fr"
    for text, expected in [
        ("Quelle est la température ?", "fr"),
        ("What is the temperature?", "en"),
        ("قداش الحرارة؟", "ar-TN"),
        ("ما هي درجة حرارة الهواء؟", "ar"),
        ("9adech skhouna?", "aeb-Latn"),
        ("Quelle est la température ?", "fr"),
    ]:
        r = c.post(
            "/api/chat", json={"message": text, "context_language": previous}
        ).json()
        assert r["language"] == expected
        previous = r["language"]


def test_all_templates_translated():
    for key, values in TEXT.items():
        assert len(values) == len(LOCALES), key


def test_llm_fake_measurements_ignored(station, monkeypatch):
    c, m = station

    async def fake(*a, **kw):
        return {
            "intent": "temperature",
            "message": "La température est 99.9 °C et la pompe fonctionne.",
        }, "llm-validated"

    monkeypatch.setattr(m, "extract", fake)
    r = c.post("/api/chat", json={"message": "What is the temperature?"}).json()
    assert r["language"] == "en"
    assert "24.6" in r["reply"]
    assert "99.9" not in r["reply"]
    assert "Air temperature" in r["reply"]
    assert m.ctrl.active is None


def test_llm_fake_confirmation_ignored(station, monkeypatch):
    c, m = station

    async def fake(*a, **kw):
        return {
            "intent": "clarify",
            "message": "Pompe activée, 100 litres distribués.",
        }, "llm-validated"

    monkeypatch.setattr(m, "extract", fake)
    r = c.post("/api/chat", json={"message": "Hello"}).json()
    assert r["language"] == "en"
    assert "No action was executed" in r["reply"]
    assert "100" not in r["reply"]
    assert m.ctrl.active is None


def test_model_cannot_invent_action(station, monkeypatch):
    c, m = station

    async def fake(*a, **kw):
        return {"intent": "water", "zone": 1, "duration": 3}, "llm-validated"

    monkeypatch.setattr(m, "extract", fake)
    r = c.post("/api/chat", json={"message": "Hello"}).json()
    assert r["intent"] == "clarify"
    assert m.ctrl.active is None


def test_model_cannot_change_explicit_zone(station, monkeypatch):
    c, m = station

    async def fake(*a, **kw):
        return {"intent": "water", "zone": 2, "duration": 3}, "llm-validated"

    monkeypatch.setattr(m, "extract", fake)
    r = c.post("/api/chat", json={"message": "Water zone 1 for 3 seconds"}).json()
    assert r["fallback_reason"] == "semantic_conflict"
    assert m.ctrl.active["zone"] == 1


def test_missing_sensor_no_invented_value(station):
    c, m = station
    m.ctrl.zones[1].update(valid=False, moisture=88)
    r = c.post("/api/chat", json={"message": "Show soil moisture in zone 1"}).json()
    assert "invalid sensor" in r["reply"]
    assert "88" not in r["reply"]
    assert r["facts"]["zones"][0]["moisture"] is None


def test_stale_reading_not_announced(station):
    c, m = station
    m.ctrl.last_seen = 0
    r = c.post("/api/chat", json={"message": "What is the temperature?"}).json()
    assert "offline" in r["reply"]
    assert "24.6" not in r["reply"]
    assert not r["facts"]


def test_fallback_keeps_language(station, monkeypatch):
    c, m = station

    async def fake(*a, **kw):
        return {
            "intent": "temperature",
            "_fallback_reason": "timeout",
        }, "fallback-rules"

    monkeypatch.setattr(m, "extract", fake)
    r = c.post("/api/chat", json={"message": "What is the air temperature?"}).json()
    assert r["language"] == "en"
    assert r["fallback_reason"] == "timeout"
    assert "Air temperature" in r["reply"]


@pytest.mark.parametrize(
    "failure,expected",
    [
        ("timeout", "timeout"),
        ("quota", "rate_limit"),
        ("authentication", "authentication"),
        ("json", "invalid_output"),
    ],
)
def test_sanitized_fallback_reason(monkeypatch, failure, expected):
    async def fake(*a, **kw):
        request = httpx.Request(
            "POST", "https://api.groq.com/openai/v1/chat/completions"
        )
        if failure == "timeout":
            raise httpx.ReadTimeout("private details", request=request)
        if failure in ("quota", "authentication"):
            return httpx.Response(
                429 if failure == "quota" else 401,
                request=request,
                text="private details",
            )
        return httpx.Response(
            200,
            request=request,
            json={"choices": [{"message": {"content": "NOT JSON"}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    cfg = {
        "enabled": True,
        "key": "fake",
        "base": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
    }
    r, engine = asyncio.run(extract("What is the temperature?", config=cfg))
    assert engine == "fallback-rules"
    assert r["_fallback_reason"] == expected
    assert "private" not in json.dumps(r)

@pytest.mark.parametrize('text',[
    'bahi chnou na3mou twa nes9iou wela le?',
    'behi chnou na3mlou tawa nes9iw wella le?',
    'chnou na3mou taw?',
])
@pytest.mark.parametrize('previous',['fr','en','aeb-Latn'])
def test_tunisian_deliberation_language(text,previous):
    assert detect_locale(text,previous)=='aeb-Latn'

@pytest.mark.parametrize('previous',['fr','en','aeb-Latn'])
def test_deliberation_reply_no_pump(station,previous):
    c,m=station
    r=c.post('/api/chat',json={'message':'bahi chnou na3mou twa nes9iou wela le?','context_language':previous}).json()
    assert r['language']=='aeb-Latn'
    assert r['intent']=='recommend'
    assert 'El zone 1' in r['reply']
    assert 'Ma chaghalt 7atta pompe' in r['reply']
    assert m.ctrl.active is None

@pytest.mark.parametrize('text,locale',[
    ('What should we do now, water or not?','en'),
    ('Est-ce qu’on arrose maintenant ou pas ?','fr'),
])
def test_switch_after_derja_deliberation(text,locale):
    assert detect_locale(text,'aeb-Latn')==locale
