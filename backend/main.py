import asyncio, contextlib, json, os, secrets, sqlite3, time, re
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, SecretStr
from .core import Controller, RuleError, interpret
from .language import extract
from .responses import detect_locale, tr, readings, error_reply, recommendation
from .voice import transcribe
from .derja import evidence,canonicalize
from . import llm_runtime

MODE = os.getenv("DEVICE_MODE", "simulation")
if MODE not in ("simulation", "hardware"):
    raise RuntimeError("Invalid DEVICE_MODE")
DIRECT_GROQ_SETUP = os.getenv("DIRECT_GROQ_SETUP", "0") == "1"
if DIRECT_GROQ_SETUP and MODE != "simulation":
    raise RuntimeError("Direct Groq setup is restricted to simulation")
OPERATOR_TOKEN = os.getenv("OPERATOR_TOKEN", "")
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN", "")
if MODE == "hardware" and (len(OPERATOR_TOKEN) < 16 or len(DEVICE_TOKEN) < 16):
    raise RuntimeError(
        "Hardware mode requires OPERATOR_TOKEN and DEVICE_TOKEN of at least 16 characters"
    )
DB_PATH = os.getenv("DB_PATH", str(Path(__file__).parent / "Smart Irrigation.sqlite3"))
ctrl = Controller(MODE)
lock = asyncio.Lock()
context_zone = None
_pending_voice = {}


def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, ts REAL, kind TEXT, message TEXT, detail TEXT)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS samples (id INTEGER PRIMARY KEY, ts REAL, zone1 REAL, zone2 REAL, temperature REAL, humidity REAL)"
    )
    return con


def event(kind, message, detail=None):
    with db() as con:
        con.execute(
            "INSERT INTO events(ts,kind,message,detail) VALUES (?,?,?,?)",
            (
                time.time(),
                kind,
                message,
                json.dumps(detail, ensure_ascii=False) if detail else None,
            ),
        )


def authorize(request: Request):
    if OPERATOR_TOKEN and not secrets.compare_digest(
        request.headers.get("Authorization", ""), "Bearer " + OPERATOR_TOKEN
    ):
        raise HTTPException(401, "Clé opérateur requise.")


def session_key(request: Request):
    if not DIRECT_GROQ_SETUP:
        return None
    sid = request.headers.get("X-Smart-Irrigation-Session", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,100}", sid):
        raise HTTPException(400, "Session navigateur absente. Actualise la page.")
    return sid


def device_auth(request: Request):
    if MODE != "hardware":
        raise HTTPException(409, "API matérielle désactivée en simulation.")
    if not secrets.compare_digest(
        request.headers.get("X-Device-Token", ""), DEVICE_TOKEN
    ):
        raise HTTPException(401, "Clé appareil invalide.")


async def ticker():
    i = 0
    while True:
        await asyncio.sleep(1)
        async with lock:
            llm_runtime.expire_sessions()
            expire_confirmations()
            outcome = ctrl.tick()
            if outcome:
                event(
                    outcome,
                    {
                        "completed": "Arrosage simulé terminé.",
                        "safety_stop": "Arrêt automatique : condition de sécurité.",
                        "ack_timeout": "Délai de confirmation dépassé : ordre d’arrêt envoyé.",
                    }[outcome],
                )
            i += 1
            if i % 3 == 0 and ctrl.online():
                with db() as c:
                    c.execute(
                        "INSERT INTO samples(ts,zone1,zone2,temperature,humidity) VALUES (?,?,?,?,?)",
                        (
                            time.time(),
                            ctrl.zones[1]["moisture"],
                            ctrl.zones[2]["moisture"],
                            ctrl.temperature,
                            ctrl.humidity,
                        ),
                    )
                    c.execute(
                        "DELETE FROM samples WHERE id NOT IN (SELECT id FROM samples ORDER BY id DESC LIMIT 28800)"
                    )


@asynccontextmanager
async def lifespan(app):
    db().close()
    event("system", f"Station démarrée en mode {MODE}.")
    if MODE == "hardware":
        ctrl.stop()
    task = asyncio.create_task(ticker())
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Smart Irrigation Station API", version="1.0.0", lifespan=lifespan)


class Water(BaseModel):
    model_config = ConfigDict(extra="forbid")
    zone: int = Field(ge=1, le=2)
    duration: float = Field(ge=1, le=900, allow_inf_nan=False)
    conditional: bool = False


class Orientation(BaseModel):
    zone: int = Field(ge=1, le=2)


class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    context_zone: int | None = Field(default=None, ge=1, le=2)
    context_intent:str|None=Field(default=None,pattern='^(temperature|status|recommend|overview|water|orient|stop|help|clarify)$')
    input_source:str=Field(default='text',pattern='^(text|voice)$')
    response_language:str|None=Field(default=None,pattern='^(fr|en|ar|ar-TN|aeb-Latn)$')
    context_language: str | None = Field(
        default=None, pattern="^(fr|en|ar|ar-TN|aeb-Latn)$"
    )


class Simulation(BaseModel):
    zone1: float | None = Field(default=None, ge=0, le=100)
    zone2: float | None = Field(default=None, ge=0, le=100)
    tank_ok: bool | None = None
    sensor1_ok: bool | None = None
    sensor2_ok: bool | None = None


class Telemetry(BaseModel):
    zone1: float = Field(ge=0, le=100, allow_inf_nan=False)
    zone2: float = Field(ge=0, le=100, allow_inf_nan=False)
    temperature: float = Field(ge=-40, le=85, allow_inf_nan=False)
    humidity: float = Field(ge=0, le=100, allow_inf_nan=False)
    sensor1_ok: bool
    sensor2_ok: bool
    tank_ok: bool
    emergency: bool
    nozzle_zone: int = Field(default=0, ge=0, le=2)
    dry_run: bool = True
    calibrated: bool = False
    tank_monitored: bool = False
    software_stop_enabled: bool = False
    command_id: int = Field(ge=0)
    phase: str = Field(
        pattern="^(idle|positioning|watering|completed|stopped|rejected|oriented)$"
    )


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "mode": MODE,
        "version": "1.0.0",
        "auth_required": bool(OPERATOR_TOKEN),
        "direct_groq_setup": DIRECT_GROQ_SETUP,
        "chat_engine": "llm-with-fallback"
        if llm_runtime.status()["configured"]
        else "validated-intents",
    }


class LLMConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_key: SecretStr
    model: str = "openai/gpt-oss-120b"


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError):
    # Never echo request inputs (a malformed request could contain a secret).
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Paramètres invalides. Vérifie les champs et les limites autorisées."
        },
    )


@app.get("/api/llm/status", dependencies=[Depends(authorize)])
def llm_status(request: Request):
    return {
        **llm_runtime.status(session_key(request)),
        "can_configure": DIRECT_GROQ_SETUP or bool(OPERATOR_TOKEN),
    }


@app.post("/api/llm/configure", dependencies=[Depends(authorize)])
async def llm_configure(body: LLMConfig, request: Request):
    if not OPERATOR_TOKEN and not DIRECT_GROQ_SETUP:
        raise HTTPException(
            403, "Active une clé opérateur côté serveur avant de configurer Groq."
        )
    try:
        result = await llm_runtime.configure(
            body.api_key.get_secret_value(), body.model, session_key(request)
        )
    except llm_runtime.ProviderError as e:
        raise HTTPException(400, str(e)) from None
    return {
        **result,
        "message": "Connexion réelle à Groq vérifiée. LLM activé ; clé conservée en mémoire serveur uniquement.",
    }


@app.post("/api/llm/disconnect", dependencies=[Depends(authorize)])
async def llm_disconnect(request: Request):
    if not OPERATOR_TOKEN and not DIRECT_GROQ_SETUP:
        raise HTTPException(403, "Accès protégé requis.")
    llm_runtime.clear(session_key(request))
    return {
        "message": "Clé retirée de la configuration en mémoire. Révoque-la aussi dans Groq si nécessaire."
    }


@app.get("/api/state", dependencies=[Depends(authorize)])
def state():
    return ctrl.snapshot()


@app.get("/api/events", dependencies=[Depends(authorize)])
def events():
    with db() as c:
        return [
            dict(x)
            for x in c.execute("SELECT * FROM events ORDER BY id DESC LIMIT 100")
        ]


@app.get("/api/samples", dependencies=[Depends(authorize)])
def samples():
    with db() as c:
        return [
            dict(x)
            for x in reversed(
                c.execute("SELECT * FROM samples ORDER BY id DESC LIMIT 120").fetchall()
            )
        ]


def water_response(body):
    try:
        cmd = ctrl.start(body.zone, body.duration, body.conditional)
    except RuleError as e:
        event("refused", str(e))
        raise HTTPException(409, str(e))
    if cmd is None:
        msg = f"Zone {body.zone} déjà suffisamment humide ({ctrl.zones[body.zone]['moisture']:.0f} % ≥ {ctrl.limits.threshold:.0f} %). Aucun arrosage lancé."
        event("skipped", msg)
        return {"accepted": False, "message": msg}
    msg = f"{'Simulation lancée' if MODE == 'simulation' else 'Commande envoyée, en attente de confirmation ESP32'} : zone {body.zone}, {body.duration:g} s. Orientation de la buse avant activation de la pompe."
    event("command", msg, cmd)
    return {"accepted": True, "message": msg, "command": cmd}


@app.post("/api/water", dependencies=[Depends(authorize)])
async def water(body: Water):
    async with lock:
        return water_response(body)


@app.post("/api/orient", dependencies=[Depends(authorize)])
async def orient(body: Orientation):
    async with lock:
        try:
            cmd = ctrl.orient(body.zone)
        except RuleError as e:
            raise HTTPException(409, str(e))
        event("command", f"Orientation seule vers la zone {body.zone}.", cmd)
        return {
            "message": f"Orientation {'simulée' if MODE == 'simulation' else 'demandée'} vers la zone {body.zone}, pompe arrêtée.",
            "command": cmd,
        }


@app.post("/api/stop", dependencies=[Depends(authorize)])
async def stop():
    async with lock:
        _pending_voice.clear()
        cmd = ctrl.stop(emergency=True)
        event("stop", "Arrêt de sécurité demandé ; réarmement nécessaire.", cmd)
        return {
            "message": "Arrêt simulé et verrouillage actif."
            if MODE == "simulation"
            else "Ordre d’arrêt envoyé. La coupure matérielle reste indépendante du réseau.",
            "command": cmd,
        }


@app.post("/api/rearm", dependencies=[Depends(authorize)])
async def rearm():
    async with lock:
        if not ctrl.online() or not ctrl.tank_ok or ctrl.active:
            raise HTTPException(
                409,
                "Réarmement impossible : vérifier liaison, réservoir et absence d’arrosage.",
            )
        if MODE == "hardware" and (
            not ctrl.latest_command
            or ctrl.latest_command["action"] != "stop"
            or ctrl.device_ack["command_id"] != ctrl.latest_command["id"]
            or ctrl.device_ack["phase"] != "stopped"
        ):
            raise HTTPException(
                409, "Attendre la confirmation de l’arrêt par l’ESP32 avant de réarmer."
            )
        ctrl.emergency = False
        event("system", "Verrou logiciel réarmé.")
        return {"message": "Système réarmé."}


@app.post("/api/simulation", dependencies=[Depends(authorize)])
async def simulate(body: Simulation):
    if MODE != "simulation":
        raise HTTPException(409, "Réglages de simulation désactivés sur matériel.")
    async with lock:
        for i in [1, 2]:
            value = getattr(body, "zone" + str(i))
            if value is not None:
                ctrl.zones[i]["moisture"] = value
            valid = getattr(body, "sensor" + str(i) + "_ok")
            if valid is not None:
                ctrl.zones[i]["valid"] = valid
        if body.tank_ok is not None:
            ctrl.tank_ok = body.tank_ok
        event(
            "simulation",
            "Scénario de démonstration modifié.",
            body.model_dump(exclude_none=True),
        )
        return ctrl.snapshot()


def perform_action(parsed,locale):
    z=parsed.get('zone')
    if parsed['intent']=='orient':
        cmd=ctrl.orient(z);event('command',f'Orientation seule zone {z}.',cmd)
        return tr('orient_sim' if MODE=='simulation' else 'orient_sent',locale,zone=z),{'zone':z,'pump_requested':False}
    duration=parsed.get('duration',3)
    result=water_response(Water(zone=z,duration=duration,conditional=parsed.get('conditional',False)))
    facts={'zone':z,'duration':duration,'accepted':result['accepted']}
    if not result['accepted']:return tr('skipped',locale,zone=z,moisture=ctrl.zones[z]['moisture'],threshold=ctrl.limits.threshold),facts
    key='water_sim' if MODE=='simulation' else 'water_dryrun' if ctrl.device_flags['dry_run'] else 'water_sent'
    return tr(key,locale,zone=z,duration=duration),facts

def voice_owner(request):
    if DIRECT_GROQ_SETUP:return session_key(request)
    return request.headers.get('X-Smart-Irrigation-Session','operator')

def expire_confirmations():
    for cid in list(_pending_voice):
        if _pending_voice[cid]['expires_at']<time.time():_pending_voice.pop(cid,None)


@app.post("/api/chat", dependencies=[Depends(authorize)])
async def chat(body: Chat, request: Request):
    locale = body.response_language if body.input_source=='voice' and body.response_language else detect_locale(body.message, body.context_language)
    if re.search(r"gsk_[A-Za-z0-9_-]{15,}", body.message):
        return {
            "reply": tr("secret", locale),
            "intent": "help",
            "context_zone": body.context_zone,
            "mode": MODE,
            "engine": "validated-intents",
            "language": locale,
            "reply_source": "verified-templates",
        }
    parsed, engine = await extract(
        body.message,
        body.context_zone,
        config=llm_runtime.settings(session_key(request)),
        topic=body.context_intent,
    )
    local = interpret(body.message, body.context_zone)
    if body.context_intent in ('status','recommend','overview') and re.fullmatch(r"(?:w |et |and )?(?:thenya|loula|la deuxieme|la premiere|الثانية|لولة|الاولى)[ ?؟!.]*",canonicalize(body.message).strip()):
        local={'intent':'status','zone':2 if any(x in canonicalize(body.message) for x in ['thenya','deuxieme','الثانية']) else 1}
        parsed=local
    if local.get('message','').startswith('SAFE:'):
        parsed=local
    if local['intent'] in ('recommend','overview'):
        parsed={**local,**({'_fallback_reason':parsed['_fallback_reason']} if parsed.get('_fallback_reason') else {})}
    if parsed["intent"] in ("water", "orient"):
        if local["intent"] != parsed["intent"]:
            parsed = {
                "intent": "clarify"
            }  # require an explicit supported action, never guess
        elif (local.get("zone") and parsed.get("zone") != local["zone"]) or (
            local.get("conditional") and not parsed.get("conditional")
        ) or (local['intent']=='water' and parsed.get('duration',3)!=local.get('duration',3)):
            parsed = {**local, "_fallback_reason": "semantic_conflict"}
            engine = "fallback-rules"
    async with lock:
        intent = parsed["intent"]
        z = parsed.get("zone")
        facts = {}
        try:
            if body.input_source=='voice' and intent in ('water','orient'):
                if intent=='water':Water(zone=z,duration=parsed.get('duration',3),conditional=parsed.get('conditional',False))
                else:Orientation(zone=z)
                expire_confirmations();owner=voice_owner(request)
                for old_id in list(_pending_voice):
                    if _pending_voice[old_id]['owner']==owner:_pending_voice.pop(old_id,None)
                if len(_pending_voice)>=256:raise HTTPException(429,'Trop de confirmations en attente.')
                cid=secrets.token_urlsafe(24);expires=time.time()+60
                _pending_voice[cid]={'owner':owner,'parsed':dict(parsed),'language':locale,'expires_at':expires}
                reply=tr('voice_confirm',locale,action=tr('action_water' if intent=='water' else 'action_orient',locale),zone=z,duration=(' · '+str(parsed.get('duration',3))+' s') if intent=='water' else '')
                return {'reply':reply,'intent':intent,'context_zone':z,'mode':MODE,'engine':engine,'language':locale,'reply_source':'verified-templates','facts':{'action_executed':False},'confirmation':{'id':cid,'expires_at':expires},'fallback_reason':parsed.get('_fallback_reason')}
            if intent in ('water','orient'):
                reply,facts=perform_action(parsed,locale)
            elif intent == "stop":
                _pending_voice.clear()
                ctrl.stop(emergency=True)
                event("stop", "Arrêt demandé via assistant.")
                reply = tr("stop", locale)
            elif intent in ('recommend','overview'):
                greet=bool(re.search(r'(?i)(3a?slema|3asslema|bonjour|hello|عسلامة|مرحبا)',body.message))
                reply,facts=recommendation(ctrl,locale,include_temperature=intent=='overview',greet=greet)
            elif intent in ("temperature", "status"):
                reply = readings(ctrl, locale, z, temperature=intent == "temperature")
                if ctrl.online():
                    facts = (
                        {
                            "observed_at": ctrl.last_seen,
                            "temperature": ctrl.temperature,
                            "humidity": ctrl.humidity,
                        }
                        if intent == "temperature"
                        else {
                            "observed_at": ctrl.last_seen,
                            "zones": [
                                {
                                    "zone": i,
                                    "moisture": ctrl.zones[i]["moisture"]
                                    if ctrl.zones[i]["valid"]
                                    else None,
                                    "valid": ctrl.zones[i]["valid"],
                                }
                                for i in ([z] if z in (1, 2) else [1, 2])
                            ],
                        }
                    )
            elif intent == "clarify":
                # Ignore free model-generated text: clarification is a reviewed template too.
                gate=parsed.get('message','')
                reply=tr('gate_'+gate[5:],locale) if gate.startswith('SAFE:') else tr("clarify", locale)
            else:
                reply = tr("help", locale)
        except HTTPException as e:
            reply = error_reply(str(e.detail), locale)
        except RuleError as e:
            reply = error_reply(str(e), locale)
        except (ValueError, KeyError, TypeError):
            reply = tr("refused", locale, reason=tr("error_generic", locale))
        event(
            "chat",
            body.message,
            {
                "reply": reply,
                "intent": intent,
                "language": locale,
                "engine": engine,
                "fallback_reason": parsed.get("_fallback_reason"),
            },
        )
        return {
            "reply": reply,
            "intent": intent,
            "context_zone": z or body.context_zone,
            "mode": MODE,
            "engine": engine,
            "language": locale,
            "reply_source": "verified-templates",
            "facts": facts,
            "understanding":evidence(body.message),
            "fallback_reason": parsed.get("_fallback_reason"),
        }


class VoiceConfirmation(BaseModel):
    id:str=Field(min_length=16,max_length=100)

@app.post('/api/voice/transcribe',dependencies=[Depends(authorize)])
async def voice_transcribe(request:Request,hint:str='auto'):
    return await transcribe(request,llm_runtime.settings(session_key(request)),hint)

@app.post('/api/voice/confirm',dependencies=[Depends(authorize)])
async def confirm_voice(body:VoiceConfirmation,request:Request):
    async with lock:
        expire_confirmations();pending=_pending_voice.get(body.id)
        if not pending or pending['owner']!=voice_owner(request):raise HTTPException(410,'Confirmation absente ou expirée. Répète ta demande.')
        _pending_voice.pop(body.id,None)
        locale=pending['language'];parsed=pending['parsed'];facts={}
        try:reply,facts=perform_action(parsed,locale)
        except HTTPException as e:reply=error_reply(str(e.detail),locale)
        except RuleError as e:reply=error_reply(str(e),locale)
        event('voice','Confirmation vocale traitée.',{'intent':parsed['intent'],'language':locale})
        return {'reply':reply,'intent':parsed['intent'],'language':locale,'engine':'validated-confirmation','reply_source':'verified-templates','mode':MODE,'facts':facts}

@app.post('/api/voice/cancel',dependencies=[Depends(authorize)])
async def cancel_voice(body:VoiceConfirmation,request:Request):
    async with lock:
        pending=_pending_voice.get(body.id)
        if pending and pending['owner']==voice_owner(request):_pending_voice.pop(body.id,None)
        return {'ok':True}

@app.get("/api/device/command", dependencies=[Depends(device_auth)])
def poll():
    return {"command": ctrl.latest_command, "server_time": time.time()}


@app.post("/api/device/telemetry", dependencies=[Depends(device_auth)])
async def telemetry(t: Telemetry):
    async with lock:
        ctrl.device_ack = {"command_id": t.command_id, "phase": t.phase}
        ctrl.nozzle_zone = t.nozzle_zone
        ctrl.last_seen = time.time()
        dht_fallback = (t.temperature == 0.0 and t.humidity == 0.0)
        ctrl.temperature = 18.0 if dht_fallback else t.temperature
        ctrl.humidity = 68.0 if dht_fallback else t.humidity
        ctrl.tank_ok = t.tank_ok
        ctrl.device_flags = {
            k: getattr(t, k)
            for k in [
                "dry_run",
                "calibrated",
                "tank_monitored",
                "software_stop_enabled",
            ]
        }
        for i in [1, 2]:
            ctrl.zones[i].update(
                moisture=getattr(t, "zone" + str(i)),
                valid=getattr(t, "sensor" + str(i) + "_ok"),
            )
        if t.emergency and not ctrl.emergency:
            ctrl.stop(emergency=True)
        a = ctrl.active
        if a and a["command_id"] == t.command_id:
            if t.phase in ["positioning", "watering"]:
                a["phase"] = t.phase
            elif t.phase in ["completed", "stopped", "rejected"]:
                ctrl.last_water[a["zone"]] = time.time()
                ctrl.active = None
                if t.phase == "completed":
                    ctrl.completed += 1
                event("device", f"ESP32 : commande {t.command_id}, {t.phase}.")
        if ctrl.active and (
            not t.tank_ok
            or (not t.sensor1_ok and ctrl.active["zone"] == 1)
            or (not t.sensor2_ok and ctrl.active["zone"] == 2)
        ):
            ctrl.stop()
        return {"ok": True, "command": ctrl.latest_command, "server_time": time.time()}


frontend = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend.exists():
    app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Unknown API endpoint")
        target = (frontend / path).resolve()
        if target.is_relative_to(frontend.resolve()) and target.is_file():
            return FileResponse(target)
        return FileResponse(frontend / "index.html")
