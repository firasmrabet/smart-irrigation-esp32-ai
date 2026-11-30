"""Deterministic irrigation domain. No language model can bypass this layer."""

import math, re, time
from dataclasses import dataclass
from .derja import canonicalize, safety_gate


class RuleError(ValueError):
    pass


def normalize(text):
    text = (
        canonicalize(text).lower()
        .strip()
        .replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("à", "a")
        .replace("أ", "ا")
        .replace("إ", "ا")
    )
    return re.sub(r"\s+", " ", text)


def interpret(text, context=None):
    t = normalize(text).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    if any(w in t for w in ["ignore les", "ignore previous", "ignore toutes"]):
        return {"intent": "help"}
    if re.search(r"\b(stop|arrete|arreter|wa9ef|wa9efha|pause|sakker|saker|skr|tafi|7abbes|habbes)\b", t) or any(
        w in t for w in ["وقّف", "وقف", "حبس", "سكر البومبة", "سكّر البومبة", "طفي البومبة"]
    ):
        return {"intent": "stop"}
    gate=safety_gate(text)
    if gate:
        return {'intent':'clarify','message':'SAFE:'+gate}
    # Numbers written as words are interpreted only immediately before a time unit.
    numbers={'one':'1','two':'2','three':'3','four':'4','five':'5','we7ed':'1','zou z':'2','zouz':'2','thletha':'3','tletha':'3','arb3a':'4','khamsa':'5','خمسة':'5','اربعة':'4','أربعة':'4','ثلاثة':'3','ثلاث':'3','زوز':'2'}
    for word,value in numbers.items():
        t=re.sub(r'(?<!\w)'+re.escape(word)+r'(?=\s+(?:second|sec|minute|min|ثوان|ثانية|دقائق|دقيقة))',value,t)
    explicit_numbers = re.findall(
        r"(?:zone|pot|الزون|زون|المنطقة|منطقة)\s*(-?\d+(?:[.,]\d+)?)", t
    )
    if any(float(n.replace(",", ".")) not in (1, 2) for n in explicit_numbers):
        return {
            "intent": "clarify",
            "message": "Seules les zones 1 et 2 sont disponibles. Quelle zone choisis-tu ?",
        }
    if "basilic" in t and ("menthe" in t or "mint" in t or "نعناع" in t):
        return {
            "intent": "clarify",
            "message": "Choisis une seule plante à la fois : basilic ou menthe.",
        }
    # A question about which zone needs watering is not a command to start the pump.
    zone_terms=any(w in t for w in ['zone','pot','زون','منطقة','مناطق','torb','torba','nebt','نبتة','تراب'])
    ask_terms=any(w in t for w in ['anahi','anehi','enahi','enhi','ani','ena zone','chniya','chnowa','chneya','3lech','3leh','علاش','test7a9','tist7a9','yest7a9','chkoun','chkou','chkon','which','quelle','quelles','faut','besoin','needs','اناهي','أناهي','انهي','تستحق','شنية','شنيا','اشكون','أي','اي ','شلزم'])
    need_terms=any(w in t for w in ['ns9i','nsa9i','nes9i','ns9','sa9i','arros','water','dry','sech','سقي','نسقي','جاف','ناشف','nechfa','nechef','mech nechfa','الماء'])
    # Tunisian deliberative question: "shall we water or not?" is advice, not permission.
    deliberative = bool(re.search(r"\b(?:nes9iou|nes9iw|nsa9iw|ns9iw|nes9i)\b",t) and re.search(r"\b(?:wela|wella)\s+(?:le|la)\b",t))
    if (zone_terms and ask_terms and need_terms) or deliberative:
        has_temperature=any(w in t for w in ['s5ana','sخana','skhouna','temperature','حرارة','سخانة'])
        return {'intent':'overview' if has_temperature else 'recommend'}
    z = None
    if re.search(
        r"\b(zone|pot|z|zone numero|الزون|زون|المنطقة|منطقة)\s*(1|un|une)\b", t
    ) or any(w in t for w in ["الاولى", "الأولى", "الاول", "لولة", "loula"]):
        z = 1
    if re.search(
        r"\b(zone|pot|z|zone numero|الزون|زون|المنطقة|منطقة)\s*(2|deux)\b", t
    ) or any(w in t for w in ["الثانية", "الثاني", "thenya", "thenia"]):
        if z:
            return {
                "intent": "clarify",
                "message": "Choisis une seule zone à la fois : zone 1 ou zone 2.",
            }
        z = 2
    if any(x in t for x in ["basilic", "basil", "حبق"]) and z is None:
        z = 1
    if ("menthe" in t or "mint" in t or "نعناع" in t) and z is None:
        z = 2
    if any(
        w in t
        for w in [
            "oriente",
            "orienter",
            "tourne",
            "tourner",
            "wajjah",
            "وجّه",
            "وجه",
            "point the",
            "rotate",
            "turn the",
            "orient the",
        ]
    ):
        if z is None:
            return {
                "intent": "clarify",
                "message": "Vers quelle zone orienter la buse : 1 ou 2 ?",
            }
        return {"intent": "orient", "zone": z}
    water = bool(
        re.search(
            r"\b(arrose|arroze|arose|aroze|arroser|arrosage|irrigue|irriguer|es9i|es9iha|sa9i|s9i|is9i|water)\b",
            t,
        )
    ) or any(w in t for w in ["اسقي", "اسق ", "سقي"])
    if any(x in t for x in ['rtouba','رطوبة']) and not water:
        if any(w in t for w in ['jaw','air','جو','هواء']):return {'intent':'temperature'}
        return {'intent':'status','zone':z}
    if water and any(
        x in t
        for x in [
            "ne pas",
            "n’arrose",
            "n'arrose",
            "sans arroser",
            "comment ",
            "pourquoi ",
            "exemple",
            "si je dis",
            "ما تسقي",
            "ما تسقيش",
            "لا تسق",
            "don’t",
            "do not",
            "don't",
            "how much",
            "how to",
            "why ",
            "what ",
        ]
    ):
        return {
            "intent": "clarify",
            "message": "Aucun arrosage lancé. Pour une action, indique explicitement la zone et la durée ; pour un arrêt, écris « stop ».",
        }
    if water:
        if z is None:
            z = context
        if z is None:
            return {
                "intent": "clarify",
                "message": "Quelle zone souhaites-tu arroser : 1 ou 2 ? Précise aussi la durée, par exemple « zone 1 pendant 3 secondes ».",
            }
        if re.search(r"\b(hours?|heures?)\b", t) or any(w in t for w in ["ساعات", "ساعة"]):
            return {
                "intent": "clarify",
                "message": "Pour cette maquette, utilise une durée en secondes ou en minutes (max 15 min).",
            }
        min_match = re.search(
            r"(-?\d+(?:[.,]\d+)?)\s*(minutes?|mins?|min\b|دقائق|دقايق|دقيقة)", t
        )
        sec_match = re.search(
            r"(-?\d+(?:[.,]\d+)?)\s*(secondes?|secs?|s\b|ثواني|ثوان|ثانية|seconds?)", t
        )
        remaining_text = re.sub(
            r"(?:zone|pot|z|الزون|زون|المنطقة|منطقة)\s*[12]\b", "", t
        )
        if not min_match and not sec_match and re.search(r"(?<!\w)\d+", remaining_text):
            return {
                "intent": "clarify",
                "message": "Précise la durée en secondes ou en minutes (max 15 min).",
            }
        if min_match:
            duration = float(min_match.group(1).replace(",", ".")) * 60
        elif sec_match:
            duration = float(sec_match.group(1).replace(",", "."))
        else:
            duration = 3
        conditional = any(
            x in t
            for x in ["si ", "seulement", "if ", "كان", "ken ", "sech", "ناشف", "sec "]
        )
        return {
            "intent": "water",
            "zone": z,
            "duration": duration,
            "conditional": conditional,
        }
    if z is None and any(x in t for x in ["la deuxieme", "الثانية"]):
        z = 2
    if z is None and any(x in t for x in ["la premiere", "الاولى"]):
        z = 1
    if any(
        x in t
        for x in [
            "temperature",
            "température",
            "حرارة",
            "سخانة",
            "s5ana",
            "skhouna",
            "chaud",
            "temp ",
        ]
    ):
        return {"intent": "temperature"}
    if (
        any(
            x in t
            for x in [
                "humid",
                "رطوبة",
                "naشف",
                "ناشف",
                "sech",
                "etat",
                "mesure",
                "حالة",
                "dryness",
                "moisture",
                "condition",
                "both zones",
                "rtouba",
                "status",
                "kifech",
                "كيفاش",
                "et la",
                "et le",
            ]
        )
        or z
    ):
        return {"intent": "status", "zone": z}
    return {"intent": "help"}


@dataclass
class Limits:
    max_duration: float = 900
    threshold: float = 35
    cooldown: float = 15
    stale_after: float = 8
    session_budget: float = 3600


class Controller:
    def __init__(self, mode="simulation", clock=time.time):
        self.mode = mode
        self.clock = clock
        self.limits = Limits()
        self.zones = {
            1: {"moisture": 24.0, "valid": True, "name": "Basilic", "angle": 0},
            2: {"moisture": 67.0, "valid": True, "name": "Menthe", "angle": 180},
        }
        self.nozzle_zone = 0
        self.temperature = 24.6
        self.humidity = 58.0
        self.last_seen = self.clock() if mode == "simulation" else 0
        self.tank_ok = True
        self.emergency = False
        self.active = None
        self.used = 0.0
        self.last_water = {1: 0.0, 2: 0.0}
        self.latest_command = None
        self.sequence = int(self.clock() * 1000)
        self.completed = 0
        self.device_flags = {
            "dry_run": mode == "simulation",
            "calibrated": mode == "simulation",
            "tank_monitored": mode == "simulation",
            "software_stop_enabled": False,
        }
        self.device_ack = {"command_id": 0, "phase": "idle"}

    def online(self):
        return self.clock() - self.last_seen <= self.limits.stale_after

    def _command(self, action, **kwargs):
        self.sequence += 1
        self.latest_command = {
            "id": self.sequence,
            "action": action,
            "issued_at": self.clock(),
            **kwargs,
        }
        return self.latest_command

    def start(self, zone, duration, conditional=False):
        now = self.clock()
        if zone not in self.zones:
            raise RuleError("Zone inconnue.")
        if not math.isfinite(duration) or not 1 <= duration <= self.limits.max_duration:
            raise RuleError("La durée doit être comprise entre 1 seconde et 15 minutes (900 s).")
        if self.emergency:
            raise RuleError(
                "Arrêt de sécurité actif. Réarme le système avant toute commande."
            )
        if not self.online():
            raise RuleError("ESP32 hors ligne ou télémétrie périmée. Arrosage refusé.")
        if not self.tank_ok:
            raise RuleError("Niveau du réservoir insuffisant. Arrosage refusé.")
        if not self.zones[zone]["valid"]:
            raise RuleError("Sonde de cette zone invalide. Arrosage refusé.")
        if self.active:
            raise RuleError(
                "Un arrosage est déjà en cours. Attends la fin ou arrête-le."
            )
        remaining = self.limits.cooldown - (now - self.last_water[zone])
        if remaining > 0:
            raise RuleError(
                f"Infiltration en cours : attends encore {math.ceil(remaining)} s pour cette zone."
            )
        if self.used + duration > self.limits.session_budget:
            raise RuleError(
                "Budget de sécurité de la session atteint (60 s). Redémarrage de session requis après vérification."
            )
        if conditional and self.zones[zone]["moisture"] >= self.limits.threshold:
            return None
        cmd = self._command(
            "water", zone=zone, duration=duration, angle=self.zones[zone]["angle"]
        )
        self.used += duration
        self.active = {
            "zone": zone,
            "duration": duration,
            "start": now,
            "ends_at": now + duration + 1,
            "phase": "positioning" if self.mode == "simulation" else "pending",
            "command_id": cmd["id"],
        }
        return cmd

    def orient(self, zone):
        if zone not in self.zones:
            raise RuleError("Zone inconnue.")
        if self.emergency or not self.online():
            raise RuleError(
                "Station indisponible ou verrouillée : orientation refusée."
            )
        if self.active:
            raise RuleError("Arrête l’arrosage avant de déplacer la buse.")
        cmd = self._command("orient", zone=zone, angle=self.zones[zone]["angle"])
        if self.mode == "simulation":
            self.nozzle_zone = zone
        return cmd

    def stop(self, emergency=False):
        if self.active:
            self.last_water[self.active["zone"]] = self.clock()
        self.active = None
        if emergency:
            self.emergency = True
        return self._command("stop")

    def tick(self, dt=1):
        now = self.clock()
        if self.mode == "simulation":
            self.last_seen = now
            for z in self.zones.values():
                z["moisture"] = max(0, z["moisture"] - 0.007 * dt)
        if self.active:
            a = self.active
            if (
                not self.tank_ok
                or self.emergency
                or not self.online()
                or not self.zones[a["zone"]]["valid"]
            ):
                self.stop()
                return "safety_stop"
            if self.mode == "simulation":
                if now >= a["start"] + 1:
                    a["phase"] = "watering"
                    self.nozzle_zone = a["zone"]
                    self.zones[a["zone"]]["moisture"] = min(
                        100, self.zones[a["zone"]]["moisture"] + 1.8 * dt
                    )
                if now >= a["ends_at"]:
                    self.last_water[a["zone"]] = now
                    self.completed += 1
                    self.active = None
                    return "completed"
            elif now > a["ends_at"] + 6:
                self.stop()
                return "ack_timeout"
        return None

    def snapshot(self):
        return {
            "mode": self.mode,
            "device_flags": self.device_flags,
            "device_ack": self.device_ack,
            "nozzle_zone": self.nozzle_zone,
            "online": self.online(),
            "last_seen": self.last_seen,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "tank_ok": self.tank_ok,
            "emergency": self.emergency,
            "active": self.active,
            "used": round(self.used, 1),
            "completed": self.completed,
            "zones": [
                {
                    "id": k,
                    **v,
                    "moisture": round(v["moisture"], 1),
                    "cooldown": max(
                        0,
                        math.ceil(
                            self.limits.cooldown - (self.clock() - self.last_water[k])
                        ),
                    ),
                }
                for k, v in self.zones.items()
            ],
            "limits": vars(self.limits),
            "server_time": self.clock(),
        }
