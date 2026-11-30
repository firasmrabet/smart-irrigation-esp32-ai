"""Ephemeral LLM settings. Keys are never returned, logged, or written to disk."""

import os, time
import httpx
from .language_schema import Intent

_runtime = None
_verified = False
_sessions = {}
SESSION_TTL = 7200
MAX_SESSIONS = 128
MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b")
GROQ_URL = "https://api.groq.com/openai/v1"


def expire_sessions():
    now = time.monotonic()
    for sid in list(_sessions):
        if now - _sessions[sid]["touched"] > SESSION_TTL:
            _sessions.pop(sid, None)


def settings(session=None):
    if session is not None:
        expire_sessions()
        item = _sessions.get(session)
        if item:
            item["touched"] = time.monotonic()
            return dict(item["config"])
        return {"key": "", "base": GROQ_URL, "model": MODELS[0], "enabled": False}

    if _runtime is not None:
        return dict(_runtime)
    return {
        "key": os.getenv("LLM_API_KEY", ""),
        "base": os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        "model": os.getenv("LLM_MODEL", "gpt-4o-mini"),
        "enabled": os.getenv("CHAT_PROVIDER") == "openai-compatible",
    }


def status(session=None):
    cfg = settings(session)
    if session is not None:
        return {
            "configured": bool(cfg["key"]) and cfg["enabled"],
            "voice_ready":bool(cfg["key"]) and cfg["enabled"] and "api.groq.com" in cfg["base"],
            "model": cfg["model"] if cfg["enabled"] else None,
            "verified": bool(_sessions.get(session, {}).get("verified", False)),
            "storage": "session-memory",
            "models": list(MODELS),
        }
    return {
        "configured": bool(cfg["key"]) and cfg["enabled"],
            "voice_ready":bool(cfg["key"]) and cfg["enabled"] and "api.groq.com" in cfg["base"],
        "model": cfg["model"] if cfg["enabled"] else None,
        "verified": _verified,
        "storage": "memory" if _runtime is not None else "environment",
        "models": list(MODELS),
    }


def clear(session=None):
    global _runtime, _verified
    if session is not None:
        _sessions.pop(session, None)
        return
    _runtime = {"key": "", "base": GROQ_URL, "model": MODELS[0], "enabled": False}
    _verified = False


class ProviderError(Exception):
    pass


async def configure(key, model, session=None):
    global _runtime, _verified
    if model not in MODELS:
        raise ProviderError("Modèle non autorisé.")
    if not key.startswith("gsk_") or not 20 <= len(key) <= 200:
        raise ProviderError("Format de clé Groq invalide.")
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(
                GROQ_URL + "/chat/completions",
                headers={"Authorization": "Bearer " + key},
                json={
                    "model": model,
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "system",
                            "content": "Return ONLY a JSON object with intent=status, zone=null, duration=3, conditional=false. This is a connectivity test, not a hardware action.",
                        },
                        {"role": "user", "content": "Quel est l’état des deux zones ?"},
                    ],
                },
            )
            if response.status_code == 401:
                raise ProviderError(
                    "Groq refuse cette clé : vérifie-la ou crée une nouvelle clé."
                )
            if response.status_code == 429:
                raise ProviderError("Quota Groq atteint. Attends avant de retester.")
            if response.status_code >= 400:
                raise ProviderError(
                    f"Groq a refusé le test (HTTP {response.status_code}). Vérifie le modèle et les droits du compte."
                )
            result = Intent.model_validate_json(
                response.json()["choices"][0]["message"]["content"]
            )
            if result.intent != "status":
                raise ProviderError(
                    "Réponse du modèle inattendue : configuration non activée."
                )
    except httpx.TimeoutException:
        raise ProviderError(
            "Délai Groq dépassé. La configuration n’a pas été modifiée."
        ) from None
    except httpx.HTTPError:
        raise ProviderError(
            "Connexion à Groq impossible. La configuration n’a pas été modifiée."
        ) from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise ProviderError(
            "Réponse JSON Groq invalide. Configuration non activée."
        ) from None
    cfg = {"key": key, "base": GROQ_URL, "model": model, "enabled": True}
    if session is not None:
        expire_sessions()
        if session not in _sessions and len(_sessions) >= MAX_SESSIONS:
            raise ProviderError("Trop de sessions actives. Réessaie plus tard.")
        _sessions[session] = {
            "config": cfg,
            "verified": True,
            "touched": time.monotonic(),
        }
    else:
        _runtime = cfg
        _verified = True
    return status(session)
