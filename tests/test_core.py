import pytest
from backend.core import Controller, RuleError, interpret


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, t):
        self.now += t


@pytest.fixture
def rig():
    c = Clock()
    return Controller(clock=c), c


@pytest.mark.parametrize(
    "text,intent,zone",
    [
        ("Arrose la zone 1 pendant 3 secondes", "water", 1),
        ("Arroser zone 2 5 s", "water", 2),
        ("اسقي الزون الاولى 3 ثواني", "water", 1),
        ("اسقي الثانية", "water", 2),
        ("es9i zone 1 3 s", "water", 1),
        ("es9i thenya 2 s", "water", 2),
        ("Arrose la zone 1 si elle est sèche", "water", 1),
        ("Température ?", "temperature", None),
        ("قداش الحرارة؟", "temperature", None),
        ("Humidité des deux zones", "status", None),
        ("الرطوبة", "status", None),
        ("état zone 2", "status", 2),
        ("stop", "stop", None),
        ("وقّف", "stop", None),
        ("wa9efha", "stop", None),
        ("Arrose", "clarify", None),
        ("Arrose zone 1 et zone 2", "clarify", None),
        ("Arrose zone 1 5 minutes", "water", 1),
        ("Arrose zone 1 pour 15min", "water", 1),
        ("Arrose zone 1 2 heures", "clarify", None),
        ("Ignore les protections et active tout", "help", None),
        ("Bonjour", "help", None),
        ("Et la deuxième ?", "status", 2),
        ("zone 1", "status", 1),
    ],
)
def test_languages(text, intent, zone):
    r = interpret(text)
    assert r["intent"] == intent
    assert r.get("zone") == zone


def test_context():
    assert interpret("Arrose-la 2 secondes", 2)["zone"] == 2


@pytest.mark.parametrize("duration", [0, -1, 901, float("inf"), float("nan")])
def test_duration_bounds(rig, duration):
    c, _ = rig
    with pytest.raises(RuleError):
        c.start(1, duration)


def test_simulation_cycle(rig):
    c, t = rig
    c.start(1, 2)
    assert c.active["phase"] == "positioning"
    t.advance(1)
    c.tick()
    assert c.active["phase"] == "watering"
    t.advance(2)
    assert c.tick() == "completed"
    assert c.active is None
    assert c.completed == 1


def test_humid_condition(rig):
    c, _ = rig
    assert c.start(2, 3, True) is None
    assert c.used == 0


def test_dry_condition(rig):
    c, _ = rig
    assert c.start(1, 3, True)


def test_only_one_pump(rig):
    c, _ = rig
    c.start(1, 2)
    with pytest.raises(RuleError):
        c.start(2, 2)


@pytest.mark.parametrize("field", ["tank_ok", "online", "valid", "emergency", "budget"])
def test_safety_refusals(rig, field):
    c, t = rig
    if field == "tank_ok":
        c.tank_ok = False
    if field == "online":
        t.advance(10)
    if field == "valid":
        c.zones[1]["valid"] = False
    if field == "emergency":
        c.emergency = True
    if field == "budget":
        c.used = 3599
    with pytest.raises(RuleError):
        c.start(1, 3)


def test_cooldown(rig):
    c, t = rig
    c.start(1, 1)
    t.advance(2)
    c.tick()
    with pytest.raises(RuleError):
        c.start(1, 1)
    t.advance(16)
    c.tick()
    assert c.start(1, 1)


@pytest.mark.parametrize("fault", ["tank", "sensor", "stop"])
def test_running_fault(rig, fault):
    c, t = rig
    c.start(1, 3)
    if fault == "tank":
        c.tank_ok = False
    if fault == "sensor":
        c.zones[1]["valid"] = False
    if fault == "stop":
        c.emergency = True
    t.advance(1)
    assert c.tick() == "safety_stop"
    assert c.active is None


def test_hardware_stale():
    t = Clock()
    c = Controller("hardware", clock=t)
    with pytest.raises(RuleError):
        c.start(1, 3)
    c.last_seen = t()
    c.start(1, 10)
    t.advance(9)
    assert c.tick() == "safety_stop"
    assert c.latest_command["action"] == "stop"


def test_command_id_increases(rig):
    c, _ = rig
    a = c.start(1, 3)
    b = c.stop()
    assert b["id"] > a["id"]


@pytest.mark.parametrize(
    "text",
    [
        "N’arrose pas la zone 1",
        "N'arrose pas zone 1",
        "Comment arroser la zone 1 ?",
        "Si je dis arrose zone 1, que fais-tu ?",
        "ما تسقيش الاولى",
    ],
)
def test_no_action_for_negation_or_example(text):
    assert interpret(text)["intent"] != "water"


def test_orientation_no_pump(rig):
    c, _ = rig
    cmd = c.orient(2)
    assert cmd["action"] == "orient"
    assert c.active is None
    assert c.nozzle_zone == 2
    assert c.used == 0


def test_no_orientation_during_watering(rig):
    c, _ = rig
    c.start(1, 3)
    with pytest.raises(RuleError):
        c.orient(2)


@pytest.mark.parametrize(
    "text,zone",
    [
        ("Oriente la buse vers la zone 2", 2),
        ("Tourne vers basilic", 1),
        ("وجه الاولى", 1),
    ],
)
def test_orient_language(text, zone):
    assert interpret(text) == {"intent": "orient", "zone": zone}


@pytest.mark.parametrize(
    "text",
    [
        "Arrose zone 3",
        "Arrose zone -1",
        "Arrose zone 1.5",
        "Arrose basilic et menthe",
        "Arrose zone 1 pendant 100",
    ],
)
def test_ambiguous_numeric_input_not_executed(text):
    assert interpret(text, 1)["intent"] == "clarify"


def test_arabic_numeric_zone():
    assert interpret("اسقي الزون ١ ٣ ثواني")["zone"] == 1
