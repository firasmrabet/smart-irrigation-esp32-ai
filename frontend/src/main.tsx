import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Sprout,
  LayoutDashboard,
  Activity,
  Settings2,
  ArrowUpRight,
  ArrowRight,
  Send,
  Plus,
  Droplets,
  Thermometer,
  Wind,
  ShieldCheck,
  Wifi,
  WifiOff,
  Power,
  RotateCcw,
  SlidersHorizontal,
  ChevronDown,
  Check,
  AlertTriangle,
  X,
  Download,
  FlaskConical,
  Leaf,
  Clock,
  Radio,
  ChevronRight,
  MessageSquare,
  BookOpen,
  LockKeyhole,
  Sun,
  Menu,
  Mic,
  Square,
  Maximize2,
  Minimize2,
} from "lucide-react";
import "./style.css";
type Zone = {
  id: number;
  name: string;
  moisture: number;
  valid: boolean;
  angle: number;
  cooldown: number;
};
type State = {
  nozzle_zone: number;
  device_flags: {
    dry_run: boolean;
    calibrated: boolean;
    tank_monitored: boolean;
    software_stop_enabled: boolean;
  };
  mode: string;
  online: boolean;
  last_seen: number;
  temperature: number;
  humidity: number;
  tank_ok: boolean;
  emergency: boolean;
  active: null | {
    zone: number;
    duration: number;
    start: number;
    ends_at: number;
    phase: string;
  };
  used: number;
  completed: number;
  zones: Zone[];
  limits: {
    threshold: number;
    max_duration: number;
    cooldown: number;
    session_budget: number;
  };
  server_time: number;
};
type Event = {
  id: number;
  ts: number;
  kind: string;
  message: string;
  detail: string | null;
};
type Sample = { ts: number; zone1: number; zone2: number };
type Message = {
  id: number;
  role: "user" | "assistant";
  text: string;
  time: string;
  engine?: string;
  language?: string;
  fallbackReason?: string | null;
  understanding?: {version:string;normalized:string;safety_gate:string|null;examples:{id:string;intent:string;similarity:number}[]};
};
const phaseLabel: Record<string, string> = {
  pending: "Confirmation attendue",
  positioning: "Orientation de la buse",
  watering: "Arrosage en cours",
};
const formatTime = (ts: number) =>
  new Date(ts * 1000).toLocaleTimeString("fr-FR", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
const greetings: Message[] = [
  {
    id: 0,
    role: "assistant",
    text: "Aslema ! 🌿 Je suis Smart Irrigation, ton assistant d’irrigation. Consulte tes mesures ou demande-moi d’arroser une zone. On peut parler français, anglais, arabe, tunisien ou Arabizi. Je réponds dans la langue de chaque message.",
    time: "Maintenant",
  },
];
function engineCaption(m: Message) {
  const names: Record<string, string[]> = {
    fr: ["Groq · LLM réel", "Repli local", "Smart Irrigation · Local"],
    en: ["Groq · Live LLM", "Local fallback", "Smart Irrigation · Local"],
    ar: ["Groq · نموذج فعلي", "معالجة محلية بديلة", "Smart Irrigation · محلي"],
    "ar-TN": ["Groq · موديل حقيقي", "رجوع للمعالجة المحليّة", "Smart Irrigation · محلّي"],
    "aeb-Latn": ["Groq · LLM reel", "Repli local", "Smart Irrigation · Local"],
  };
  return (names[m.language || "fr"] || names.fr)[
    m.engine === "llm-validated" ? 0 : m.engine === "fallback-rules" ? 1 : 2
  ];
}
function fallbackCaption(m: Message) {
  if (!m.fallbackReason) return "";
  const dialects: Record<string, string[]> = {
    timeout: ["المزوّد تعدّى وقت الانتظار", "El fournisseur t3adda el delai"],
    rate_limit: [
      "وصلت لحدّ الاستعمال متاع المزوّد",
      "Wsalt lel limite mta3 el fournisseur",
    ],
    authentication: [
      "المزوّد ما قبلش مفتاح API",
      "El fournisseur ma 9belch cle API",
    ],
    network: [
      "ما نجّمتش نتّصل بالمزوّد",
      "Ma najjamtech netconnecta bel fournisseur",
    ],
    invalid_output: [
      "جواب الموديل موش مطابق للصيغة المطلوبة",
      "Reponse el modele mouch conforme lel format",
    ],
    provider_error: [
      "صار مشكل عند المزوّد",
      "Sar probleme 3and el fournisseur",
    ],
    semantic_conflict: [
      "تعارض مع الطلب الواضح متاعك",
      "Ta3arod m3a el talab el wadha7 mte3ek",
    ],
  };
  if (m.language === "ar-TN" || m.language === "aeb-Latn")
    return (dialects[m.fallbackReason] || dialects.provider_error)[
      m.language === "ar-TN" ? 0 : 1
    ];
  const reasons: Record<string, string[]> = {
    timeout: [
      "Délai du fournisseur dépassé",
      "Provider timeout",
      "انتهت مهلة المزوّد",
    ],
    rate_limit: [
      "Quota du fournisseur atteint",
      "Provider rate limit reached",
      "تم بلوغ حد استخدام المزوّد",
    ],
    authentication: [
      "Clé refusée par le fournisseur",
      "Provider rejected the API key",
      "رفض المزوّد مفتاح API",
    ],
    network: [
      "Connexion au fournisseur indisponible",
      "Provider connection unavailable",
      "تعذّر الاتصال بالمزوّد",
    ],
    invalid_output: [
      "Réponse structurée du modèle invalide",
      "Invalid model structured output",
      "استجابة النموذج غير صالحة",
    ],
    provider_error: [
      "Erreur du fournisseur",
      "Provider error",
      "خطأ لدى المزوّد",
    ],
    semantic_conflict: [
      "Contradiction avec la demande explicite",
      "Conflict with the explicit request",
      "تعارض مع الطلب الصريح",
    ],
  };
  const language = m.language || "fr";
  const i =
    language === "en" ? 1 : language === "ar" || language === "ar-TN" ? 2 : 0;
  return (reasons[m.fallbackReason] || reasons.provider_error)[i];
}
function Plant({
  variant = 1,
  mini = false,
}: {
  variant?: number;
  mini?: boolean;
}) {
  return (
    <svg
      className={mini ? "plant-svg mini" : "plant-svg"}
      viewBox="0 0 230 210"
      aria-label={
        variant === 1 ? "Illustration de basilic" : "Illustration de menthe"
      }
    >
      <defs>
        <linearGradient id={"pot" + variant} x1="0" y1="0" x2="1" y2="1">
          <stop stopColor={variant === 1 ? "#d4aa86" : "#a5b7a4"} />
          <stop offset="1" stopColor={variant === 1 ? "#b57b58" : "#6a8e7e"} />
        </linearGradient>
      </defs>
      <ellipse cx="119" cy="193" rx="68" ry="9" fill="#183e2d" opacity=".07" />
      <path
        d="M69 125H168L153 186Q119 202 84 186Z"
        fill={"url(#pot" + variant + ")"}
      />
      <ellipse
        cx="118"
        cy="126"
        rx="49"
        ry="12"
        fill={variant === 1 ? "#a77250" : "#698270"}
      />
      <ellipse cx="118" cy="125" rx="42" ry="8" fill="#443c2c" />
      <path
        d="M118 126Q109 87 122 40M119 110L83 72M118 96L153 65M121 77L101 49"
        stroke="#527b40"
        strokeWidth="4"
        fill="none"
      />
      {[
        [113, 54, -35],
        [134, 46, 40],
        [91, 78, -60],
        [143, 74, 48],
        [107, 98, -60],
        [132, 101, 55],
        [98, 47, -45],
        [123, 27, 12],
      ].map(([x, y, r], i) => (
        <g key={i} transform={`translate(${x} ${y}) rotate(${r})`}>
          <ellipse
            ry={variant === 1 ? 20 : 17}
            rx={variant === 1 ? 10 : 12}
            fill={["#365f3b", "#6c9050", "#4d7847"][i % 3]}
          />
          <path d="M0 14V-14" stroke="#bed1a2" strokeWidth=".8" opacity=".55" />
        </g>
      ))}
      <path d="M155 142V105" stroke="#353b34" strokeWidth="5" />
      <rect x="149" y="99" width="12" height="22" rx="2" fill="#313c35" />
      <circle cx="155" cy="104" r="1.5" fill="#9ad180" />
    </svg>
  );
}
function browserSession() {
  let sid = sessionStorage.getItem("Smart Irrigation-session");
  if (!sid) {
    const bytes = new Uint8Array(32);
    crypto.getRandomValues(bytes);
    sid = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem("Smart Irrigation-session", sid);
  }
  return sid;
}
function App() {
  const [state, setState] = useState<State | null>(null),
    [events, setEvents] = useState<Event[]>([]),
    [samples, setSamples] = useState<Sample[]>([]),
    [page, setPage] = useState("overview"),
    [tab, setTab] = useState("live"),
    [error, setError] = useState(""),
    [authError, setAuthError] = useState(false),
    [loginBusy, setLoginBusy] = useState(false),
    [toast, setToast] = useState(""),
    [messages, setMessages] = useState<Message[]>(greetings),
    [draft, setDraft] = useState(""),
    [sending, setSending] = useState(false),
    [context, setContext] = useState<number | undefined>(),
    [contextLanguage, setContextLanguage] = useState("fr"),
    [contextIntent,setContextIntent]=useState<string|undefined>(),
    [duration, setDuration] = useState(3),
    [target, setTarget] = useState(1),
    [conditional, setConditional] = useState(true),
    [confirm, setConfirm] = useState(false),
    [busy, setBusy] = useState(false),
    [token, setToken] = useState(
      () => sessionStorage.getItem("Smart Irrigation-token") || "",
    ),
    [tokenDraft, setTokenDraft] = useState(token),
    [groqKey, setGroqKey] = useState(""),
    [groqModel, setGroqModel] = useState("openai/gpt-oss-120b"),
    [llmStatus, setLlmStatus] = useState<{
      configured: boolean;
      verified: boolean;
      model: string | null;
      can_configure: boolean;
    } | null>(null),
    [llmBusy, setLlmBusy] = useState(false),
    [mobileNav, setMobileNav] = useState(false),
    [chatWidth, setChatWidth] = useState(() => {
      const saved = Number(localStorage.getItem("smart-irrigation-chat-width"));
      return Number.isFinite(saved) && saved >= 300 && saved <= 900
        ? saved
        : 360;
    }),
    [resizing, setResizing] = useState(false),
    [health, setHealth] = useState<{
      auth_required: boolean;
      direct_groq_setup?: boolean;
      mode: string;
      chat_engine: string;
    } | null>(null);
  const [voiceState,setVoiceState]=useState('idle');
  const [voiceHint,setVoiceHint]=useState('auto');
  const [voiceError,setVoiceError]=useState('');
  const [voiceDraft,setVoiceDraft]=useState(false);
  const [voiceLanguage,setVoiceLanguage]=useState<string|undefined>();
  const [pendingVoice,setPendingVoice]=useState<{id:string;expires_at:number}|null>(null);
  const recorder=useRef<MediaRecorder|null>(null);
  const audioStream=useRef<MediaStream|null>(null);
  const voiceTimer=useRef<ReturnType<typeof setTimeout>|null>(null);
  useEffect(()=>()=>{if(voiceTimer.current)clearTimeout(voiceTimer.current);audioStream.current?.getTracks().forEach(t=>t.stop());},[]);
  const [micBlocked,setMicBlocked]=useState(false);
  const audioInput=useRef<HTMLInputElement>(null);
  async function transcribeAudio(blob:Blob){
    setVoiceError('');setVoiceState('transcribing');
    try{
      if(blob.size>5*1024*1024)throw new Error('Audio trop volumineux : maximum 5 Mo et 30 secondes.');
      const file=blob as File;
      const ext=(file.name||'').split('.').pop()?.toLowerCase();
      const mime=blob.type||({mp3:'audio/mpeg',m4a:'audio/mp4',wav:'audio/wav',ogg:'audio/ogg',webm:'audio/webm'} as Record<string,string>)[ext||'']||'application/octet-stream';
      const r=await fetch('/api/voice/transcribe?hint='+encodeURIComponent(voiceHint),{method:'POST',headers:{'Content-Type':mime,'X-Smart-Irrigation-Session':browserSession(),...(token?{Authorization:'Bearer '+token}:{})},body:blob});
      const data=await r.json();if(!r.ok)throw new Error(typeof data.detail==='string'?data.detail:'Transcription impossible.');
      setDraft(data.text);setVoiceDraft(true);setVoiceLanguage(data.language);
      if(data.review_required)setVoiceError('Transcription incertaine : vérifie le texte puis envoie-le.');
      else await send(data.text,true,data.language);
    }catch(e){setVoiceError((e as Error).message);}finally{setVoiceState('idle');}
  }
  function microphonePolicyBlocked(){
    const doc=document as Document & {permissionsPolicy?:{allowsFeature:(name:string)=>boolean};featurePolicy?:{allowsFeature:(name:string)=>boolean}};
    const policy=doc.permissionsPolicy||doc.featurePolicy;
    return policy ? !policy.allowsFeature('microphone') : false;
  }
  function micHelp(){return window.self!==window.top
    ? 'Le micro est bloqué dans cet aperçu intégré ou par le navigateur. Ouvre Smart Irrigation dans un nouvel onglet, puis autorise le microphone dans les paramètres du site. Sinon, importe un fichier vocal ci-dessous.'
    : 'Accès micro refusé. Dans les paramètres de ce site (icône à gauche de l’adresse), autorise le microphone, vérifie les permissions système, puis recharge la page. Tu peux aussi importer un fichier vocal.';}
  async function recordVoice(){
    if(voiceState==='recording'){recorder.current?.stop();return;}
    setVoiceError('');setMicBlocked(false);
    if(microphonePolicyBlocked()){setMicBlocked(true);setVoiceError(micHelp());return;}
    if(!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder){setVoiceError('Micro indisponible : utilise HTTPS et un navigateur récent.');return;}
    if(!window.confirm('Cet audio sera envoyé à Groq pour transcription (30 s maximum). Aucun audio sauvegardé par Smart Irrigation. Autoriser ?'))return;
    try{
      setVoiceState('permission');
      const stream=await navigator.mediaDevices.getUserMedia({audio:true});audioStream.current=stream;
      const mime=['audio/webm;codecs=opus','audio/ogg;codecs=opus','audio/mp4'].find(t=>MediaRecorder.isTypeSupported(t));
      const rec=new MediaRecorder(stream,mime?{mimeType:mime}:undefined);recorder.current=rec;
      const chunks:BlobPart[]=[];let size=0;
      rec.ondataavailable=e=>{if(e.data.size){chunks.push(e.data);size+=e.data.size;if(size>5*1024*1024 && rec.state==='recording')rec.stop();}};
      rec.onerror=()=>{setVoiceError('Enregistrement interrompu.');stream.getTracks().forEach(t=>t.stop());setVoiceState('idle');};
      rec.onstop=async()=>{
        if(voiceTimer.current)clearTimeout(voiceTimer.current);stream.getTracks().forEach(t=>t.stop());setVoiceState('transcribing');
        await transcribeAudio(new Blob(chunks,{type:rec.mimeType}));
      };
      rec.start(250);setVoiceState('recording');voiceTimer.current=setTimeout(()=>{if(rec.state==='recording')rec.stop();},30000);
    }catch(e){audioStream.current?.getTracks().forEach(t=>t.stop());setVoiceState('idle');setMicBlocked(true);setVoiceError((e as Error).name==='NotFoundError'?'Aucun microphone détecté. Branche un micro ou importe un fichier vocal.':(e as Error).name==='NotReadableError'?'Micro occupé ou inaccessible. Ferme les autres applications utilisant le micro, puis réessaie.':micHelp());}
  }
  async function resolveVoice(confirmIt:boolean){
    if(!pendingVoice)return;setSending(true);
    try{const r=await api(confirmIt?'/voice/confirm':'/voice/cancel',{id:pendingVoice.id});
      if(confirmIt)setMessages(m=>[...m,{id:Date.now(),role:'assistant',text:r.reply,time:new Date().toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'}),language:r.language,engine:r.engine}]);
      setPendingVoice(null);await refresh();
    }catch(e){setVoiceError((e as Error).message);setPendingVoice(null);}finally{setSending(false);}
  }
  function startResize(e: React.PointerEvent<HTMLDivElement>) {
    e.preventDefault();
    const startX = e.clientX;
    const startWidth = chatWidth;
    let latest = startWidth;
    setResizing(true);
    document.body.style.userSelect = "none";
    document.body.style.cursor = "ew-resize";
    function onMove(ev: PointerEvent) {
      const maxW = Math.min(860, Math.max(420, window.innerWidth - 360));
      latest = Math.round(Math.min(maxW, Math.max(300, startWidth + (startX - ev.clientX))));
      setChatWidth(latest);
    }
    function onUp() {
      setResizing(false);
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
      localStorage.setItem("smart-irrigation-chat-width", String(latest));
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    }
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  }
  function toggleChatExpand() {
    const expanded = chatWidth >= 520;
    const next = expanded ? 360 : Math.min(680, Math.max(540, Math.floor(window.innerWidth * 0.48)));
    setChatWidth(next);
    localStorage.setItem("smart-irrigation-chat-width", String(next));
  }
  const chatEnd = useRef<HTMLDivElement>(null);
  async function api(path: string, body?: unknown) {
    const r = await fetch("/api" + path, {
      method: body === undefined ? "GET" : "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Smart-Irrigation-Session": browserSession(),
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    if (!r.ok) {
      const e = await r.json().catch(() => ({ detail: "Erreur réseau" }));
      throw Object.assign(
        new Error(
          typeof e.detail === "string"
            ? e.detail
            : "Paramètres invalides. Vérifie la zone et la durée.",
        ),
        { status: r.status },
      );
    }
    return r.json();
  }
  async function refresh() {
    try {
      const [s, e, p] = await Promise.all([
        api("/state"),
        api("/events"),
        api("/samples"),
      ]);
      setState(s);
      setEvents(e);
      setSamples(p);
      setError("");
      setAuthError(false);
      api("/llm/status")
        .then(setLlmStatus)
        .catch(() => {});
      fetch("/api/health")
        .then((r) => r.json())
        .then(setHealth)
        .catch(() => {});
    } catch (e) {
      const unauthorized = (e as Error & { status?: number }).status === 401;
      setAuthError(unauthorized);
      if (unauthorized) {
        setState(null);
        setLlmStatus(null);
      }
      setError((e as Error).message);
    }
  }
  async function loginOperator() {
    // Accept a copied value, full access-file line, or Markdown-escaped line.
    const raw = tokenDraft
      .normalize("NFKC")
      .replace(/\\([_=`*])/g, "$1")
      .replace(/[\u200B-\u200D\uFEFF]/g, "")
      .trim();
    const extracted = raw.match(/CLE_OPERATEUR\s*=\s*([^\r\n]+)/i)?.[1] || raw;
    const candidate = extracted
      .replace(/[`'"*]/g, "")
      .replace(/\s+/g, "")
      .trim();
    if (candidate.startsWith("gsk_")) {
      setToast(
        "Ceci est une clé Groq. Utilise ici la CLE_OPERATEUR du fichier Acces_operateur_Smart Irrigation.txt ; la clé Groq se saisit dans le second formulaire.",
      );
      setTokenDraft("");
      return;
    }
    if (!candidate) {
      setToast(
        "Copie la valeur CLE_OPERATEUR depuis ton fichier d’accès personnel.",
      );
      return;
    }
    setLoginBusy(true);
    try {
      const r = await fetch("/api/state", {
        headers: { Authorization: "Bearer " + candidate },
      });
      if (r.status === 401)
        throw new Error(
          "Clé opérateur incorrecte. Utilise le fichier d’accès actuel : la clé du serveur peut différer d’une ancienne copie.",
        );
      if (!r.ok)
        throw new Error(
          "Le serveur ne peut pas valider la connexion. Réessaie.",
        );
      const data = await r.json();
      sessionStorage.setItem("Smart Irrigation-token", candidate);
      setToken(candidate);
      setTokenDraft(candidate);
      setState(data);
      setError("");
      setAuthError(false);
      setToast(
        "Connexion opérateur vérifiée. Tu peux maintenant configurer Groq.",
      );
    } catch (e) {
      setToast((e as Error).message);
    } finally {
      setLoginBusy(false);
    }
  }
  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => {});
    refresh();
    const id = setInterval(refresh, 2000);
    return () => clearInterval(id);
  }, [token]);
  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, sending]);
  useEffect(() => {
    if (toast) {
      const id = setTimeout(() => setToast(""), 5000);
      return () => clearTimeout(id);
    }
  }, [toast]);
  async function action(path: string, body: unknown = {}) {
    setBusy(true);
    try {
      const data = await api(path, body);
      setToast(data.message || "Scénario mis à jour.");
      await refresh();
      return data;
    } catch (e) {
      setToast((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function send(text = draft, fromVoice = voiceDraft, language = voiceLanguage) {
    if (!text.trim() || sending) return;
    setDraft("");
    setVoiceDraft(false);
    setPendingVoice(null);
    setSending(true);
    const now = new Date().toLocaleTimeString("fr-FR", {
      hour: "2-digit",
      minute: "2-digit",
    });
    setMessages((m) => [
      ...m,
      { id: Date.now(), role: "user", text: text.trim(), time: now },
    ]);
    try {
      const r = await api("/chat", {
        message: text.trim(),
        context_zone: context,
        context_language: contextLanguage,
        context_intent:contextIntent,
        input_source:fromVoice?'voice':'text',
        ...(fromVoice && language?{response_language:language}:{}),
      });
      setPendingVoice(r.confirmation||null);
      setContext(r.context_zone || undefined);
      setContextLanguage(r.language || "fr");
      setContextIntent(r.intent);
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: r.reply,
          time: now,
          engine: r.engine,
          language: r.language,
          fallbackReason: r.fallback_reason,
          understanding:r.understanding,
        },
      ]);
      await refresh();
    } catch (e) {
      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: "Connexion impossible : " + (e as Error).message,
          time: now,
        },
      ]);
    } finally {
      setSending(false);
    }
  }
  function exportHistory() {
    const rows = [
      ["date", "type", "message"],
      ...events.map((e) => [
        new Date(e.ts * 1000).toISOString(),
        e.kind,
        e.message,
      ]),
    ];
    const csv =
      "\ufeff" +
      rows
        .map((row) =>
          row
            .map(
              (x) =>
                '"' +
                (/^[=+\-@\t\r]/.test(x) ? "'" + x : x).replaceAll('"', '""') +
                '"',
            )
            .join(";"),
        )
        .join("\n");
    const url = URL.createObjectURL(
      new Blob([csv], { type: "text/csv;charset=utf-8" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "Smart Irrigation-historique.csv";
    a.click();
    URL.revokeObjectURL(url);
  }
  const nav = [
    ["overview", "Vue d’ensemble", LayoutDashboard],
    ["activity", "Journal d’activité", Activity],
    ["scenarios", "Laboratoire", FlaskConical],
    ["settings", "Configuration", Settings2],
  ] as const;
  const online = state?.online && !error,
    simulation = state?.mode === "simulation" || health?.mode === "simulation";
  const selected = state?.zones.find((z) => z.id === target);
  const waterDisabled =
    busy ||
    !!state?.active ||
    !!state?.emergency ||
    !online ||
    !state?.tank_ok ||
    !selected?.valid ||
    !!selected?.cooldown;
  function Chart() {
    const data = samples.length
      ? samples
      : [
          {
            ts: Date.now() / 1000,
            zone1: state?.zones[0].moisture || 0,
            zone2: state?.zones[1].moisture || 0,
          },
        ];
    const pts = (key: "zone1" | "zone2") =>
      data
        .map(
          (s, i) =>
            `${36 + i * (614 / Math.max(1, data.length - 1))},${142 - s[key] * 1.1}`,
        )
        .join(" ");
    return (
      <div className="chart">
        <svg
          viewBox="0 0 680 180"
          role="img"
          aria-label="Évolution des indices d’humidité du sol"
        >
          {[0, 25, 50, 75, 100].map((n) => (
            <g key={n}>
              <line
                x1="36"
                x2="650"
                y1={142 - n * 1.1}
                y2={142 - n * 1.1}
                stroke="#e9ede6"
                strokeDasharray="3 5"
              />
              <text x="4" y={146 - n * 1.1} fill="#98a295" fontSize="10">
                {n}
              </text>
            </g>
          ))}
          <line
            x1="36"
            x2="650"
            y1={142 - 35 * 1.1}
            y2={142 - 35 * 1.1}
            stroke="#c6a367"
            strokeDasharray="5 4"
          />
          <text x="573" y={136 - 35 * 1.1} fontSize="9" fill="#aa8951">
            Seuil sec · 35 %
          </text>
          <polyline
            points={pts("zone2")}
            stroke="#b0bb83"
            strokeWidth="2.5"
            fill="none"
            strokeLinejoin="round"
          />
          <polyline
            points={pts("zone1")}
            stroke="#307a60"
            strokeWidth="2.5"
            fill="none"
            strokeLinejoin="round"
          />
          {data.length === 1 && (
            <>
              <circle
                cx="36"
                cy={142 - data[0].zone1 * 1.1}
                r="3"
                fill="#307a60"
              />
              <circle
                cx="36"
                cy={142 - data[0].zone2 * 1.1}
                r="3"
                fill="#b0bb83"
              />
            </>
          )}
          <text x="36" y="169" fontSize="10" fill="#98a295">
            {formatTime(data[0].ts)}
          </text>
          <text x="600" y="169" fontSize="10" fill="#98a295">
            Maintenant
          </text>
        </svg>
      </div>
    );
  }
  function EventList({ limit = 100 }: { limit?: number }) {
    return (
      <div className="event-list">
        {events.slice(0, limit).map((e) => (
          <div className="event-row" key={e.id}>
            <span
              className={
                "event-icon " +
                (e.kind === "refused" || e.kind === "stop" ? "warn" : "")
              }
            >
              {e.kind === "command" ? (
                <Droplets size={16} />
              ) : e.kind === "chat" ? (
                <MessageSquare size={15} />
              ) : e.kind === "refused" || e.kind === "stop" ? (
                <AlertTriangle size={15} />
              ) : (
                <Check size={15} />
              )}
            </span>
            <div>
              <strong>
                {(
                  {
                    command: "Commande d’arrosage",
                    chat: "Conversation",
                    refused: "Action refusée",
                    completed: "Cycle terminé",
                    simulation: "Simulation modifiée",
                    stop: "Arrêt de sécurité",
                    device: "Retour ESP32",
                    system: "Station",
                    skipped: "Arrosage non nécessaire",
                  } as Record<string, string>
                )[e.kind] || "Protection système"}
              </strong>
              <p>{e.message}</p>
            </div>
            <time>{formatTime(e.ts)}</time>
          </div>
        ))}
        {!events.length && (
          <p className="empty">Aucun événement pour le moment.</p>
        )}
      </div>
    );
  }
  return (
    <div className="app-shell">
      <aside className={"sidebar " + (mobileNav ? "open" : "")}>
        <a
          href="#"
          className="brand"
          onClick={(e) => {
            e.preventDefault();
            setPage("overview");
          }}
        >
          <span className="brand-symbol">
            <Sprout size={28} />
          </span>
          <span>
            Smart Irrigation<span className="brand-dot">.</span>
            <small>INTELLIGENT IRRIGATION</small>
          </span>
        </a>
        <div className="workspace">
          <span className="workspace-icon">
            <Leaf size={20} />
          </span>
          <div>
            Mon jardin connecté<small>Station expérimentale · 01</small>
          </div>
          <ChevronDown size={14} />
        </div>
        <div className="nav-label">ESPACE DE CULTURE</div>
        <nav>
          {nav.map(([id, label, Icon]) => (
            <button
              key={id}
              className={page === id ? "active" : ""}
              onClick={() => {
                setPage(id);
                setMobileNav(false);
              }}
            >
              <Icon size={19} />
              <span>{label}</span>
              {id === "overview" && <span className="nav-number">02</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="connection">
            <div className={"led " + (!online ? "offline" : "")} />
            <div>
              {error
                ? "Serveur inaccessible"
                : online
                  ? "Station connectée"
                  : "Station déconnectée"}
              <small>
                {simulation ? "Jumeau numérique actif" : "Liaison ESP32"}
              </small>
            </div>
            <Radio size={17} />
          </div>
          <div className="profile">
            <span>FM</span>
            <div>
              Firas Mrabet<small>Projet semestriel · ENISo</small>
            </div>
            <ShieldCheck size={17} />
          </div>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="topbar">
          <button
            className="mobile-menu icon-button"
            aria-label="Navigation"
            onClick={() => setMobileNav(!mobileNav)}
          >
            <Menu size={20} />
          </button>
          <div className="breadcrumb">
            Mon jardin <ChevronRight size={14} />
            <b>{nav.find((n) => n[0] === page)?.[1]}</b>
          </div>
          <div className="top-actions">
            <span className={"mode-badge " + (!simulation ? "hardware" : "")}>
              <span />
              {simulation ? "MODE SIMULATION" : "MODE MATÉRIEL"}
            </span>
            <span className="top-date">
              {new Date().toLocaleDateString("fr-FR", {
                day: "numeric",
                month: "long",
              })}
            </span>
            <span className="avatar">FM</span>
          </div>
        </header>
        <div
          className="content-layout"
          style={{ "--chat-width": `${chatWidth}px` } as React.CSSProperties}
        >
          <main className="main-content">
            <div className="page-heading">
              <div className="eyebrow">
                <span /> CULTIVER L’INTELLIGENCE
              </div>
              <div className="heading-row">
                <div>
                  <h1>
                    {page === "overview"
                      ? "Un jardin à votre écoute."
                      : page === "activity"
                        ? "Chaque action, une trace."
                        : page === "scenarios"
                          ? "Place à l’expérimentation."
                          : "Une station bien réglée."}
                  </h1>
                  <p>
                    {page === "overview"
                      ? "Observez, échangez et arrosez. Tout simplement."
                      : page === "activity"
                        ? "Commandes, conversations et protections, en toute transparence."
                        : page === "scenarios"
                          ? "Testez les réactions du système sans toucher au matériel."
                          : "Les paramètres et les garde-fous de votre installation."}
                  </p>
                </div>
                {page === "overview" && (
                  <button
                    className="outline-button compact"
                    onClick={() => setPage("scenarios")}
                  >
                    <SlidersHorizontal size={16} />
                    Scénarios
                  </button>
                )}
              </div>
            </div>
            {error && (
              <div className="alert error">
                <WifiOff size={18} />
                <div>
                  <b>
                    {authError
                      ? "Authentification requise"
                      : "Connexion interrompue"}
                  </b>
                  <p>
                    {error}.{" "}
                    {authError
                      ? "Utilise la clé opérateur du fichier d’accès, pas la clé API Groq."
                      : "Vérifie la connexion au serveur."}
                  </p>
                </div>
                <button
                  onClick={() => (authError ? setPage("settings") : refresh())}
                >
                  {authError ? "Se connecter" : "Réessayer"}
                </button>
              </div>
            )}
            {state?.emergency && (
              <div className="alert error">
                <LockKeyhole size={19} />
                <div>
                  <b>Arrêt de sécurité actif</b>
                  <p>Les commandes d’arrosage sont verrouillées.</p>
                </div>
                <button disabled={busy} onClick={() => action("/rearm")}>
                  Réarmer
                </button>
              </div>
            )}
            {page === "overview" && (
              <>
                {!simulation && state?.device_flags.dry_run && (
                  <div className="info-note">
                    <FlaskConical size={20} />
                    <p>
                      <b>ESP32 en essai à sec.</b> Le firmware désactive
                      physiquement la sortie de commande de pompe. Les retours
                      décrivent la séquence, pas un arrosage réel.
                    </p>
                  </div>
                )}
                <section className="hero-card">
                  <div className="hero-copy">
                    <span className="hero-tag">
                      <span />
                      {simulation
                        ? "VOTRE JARDIN, EN SIMULATION"
                        : "VOTRE STATION, EN DIRECT"}
                    </span>
                    <h2>
                      La bonne eau.
                      <br />
                      Au bon endroit.
                    </h2>
                    <p>
                      Deux zones. Une irrigation ciblée.
                      <br />
                      Une conversation suffit pour prendre soin d’elles.
                    </p>
                    <button
                      onClick={() => {
                        setDraft("Quel est l’état des deux zones ?");
                        document.getElementById("chat-input")?.focus();
                      }}
                    >
                      Parler à mon jardin <ArrowUpRight size={17} />
                    </button>
                  </div>
                  <div className="hero-art">
                    <div className="orbit orbit-1" />
                    <div className="orbit orbit-2" />
                    <div className="floating-tag">
                      <Droplets size={14} />
                      <span>Arrosage raisonné</span>
                      <span className="tiny-dot" />
                    </div>
                    <Plant />
                    <div className="hero-measure">
                      <span className="tiny-dot" />2 zones suivies en continu
                    </div>
                  </div>
                  <div className="hero-number">01 / STATION</div>
                </section>
                <section className="metric-grid">
                  <div className="metric">
                    <span className="metric-icon warm">
                      <Thermometer size={20} />
                    </span>
                    <span className="metric-label">Température de l’air</span>
                    <div>
                      {online ? state?.temperature.toFixed(1) : "—"}
                      <small>°C</small>
                    </div>
                    <footer>
                      <span className="tiny-dot" />
                      {simulation ? "Mesure simulée" : "Capteur DHT22"}
                    </footer>
                  </div>
                  <div className="metric">
                    <span className="metric-icon blue">
                      <Wind size={20} />
                    </span>
                    <span className="metric-label">Humidité de l’air</span>
                    <div>
                      {online ? state?.humidity.toFixed(0) : "—"}
                      <small>%</small>
                    </div>
                    <footer>Ambiance de la station</footer>
                  </div>
                  <div className="metric">
                    <span className="metric-icon green">
                      <Droplets size={20} />
                    </span>
                    <span className="metric-label">État de la pompe</span>
                    <div className="metric-word">
                      {state?.active
                        ? phaseLabel[state!.active!.phase] || "En cours"
                        : "Au repos"}
                    </div>
                    <footer>
                      <span
                        className={"tiny-dot " + (state?.active ? "pulse" : "")}
                      />
                      {state?.active
                        ? "Zone " +
                          state.active.zone +
                          " · " +
                          state.active.duration +
                          " s"
                        : "Prête pour la prochaine commande"}
                    </footer>
                  </div>
                </section>
                <section>
                  <div className="section-title">
                    <h2>
                      Vos zones de culture <span>02</span>
                    </h2>
                    <span className="live-label">
                      <span className="tiny-dot" />
                      Actualisation · 2 s
                    </span>
                  </div>
                  <div className="zones-grid">
                    {(state?.zones || []).map((z) => (
                      <article
                        className={
                          "zone-card " +
                          (state?.active?.zone === z.id ? "irrigating" : "")
                        }
                        key={z.id}
                      >
                        <div className="zone-top">
                          <span className="zone-index">ZONE 0{z.id}</span>
                          <span
                            className={
                              "status-pill " +
                              (!z.valid
                                ? "bad"
                                : z.moisture < 35
                                  ? "dry"
                                  : "healthy")
                            }
                          >
                            {!z.valid
                              ? "Sonde invalide"
                              : z.moisture < 35
                                ? "À arroser"
                                : "Bien hydratée"}
                          </span>
                        </div>
                        <div className="zone-body">
                          <div>
                            <h3>{z.name}</h3>
                            <p>
                              {z.id === 1
                                ? "Ocimum basilicum"
                                : "Mentha spicata"}
                            </p>
                            <div className="moisture">
                              {z.valid && online ? Math.round(z.moisture) : "—"}
                              <span>%</span>
                            </div>
                            <span className="moisture-caption">
                              Indice d’humidité du sol
                            </span>
                          </div>
                          <Plant variant={z.id} mini />
                        </div>
                        <div className="moisture-track">
                          <div
                            style={{
                              width: z.moisture + "%",
                              background:
                                z.moisture < 35 ? "#b89459" : "#528169",
                            }}
                          />
                          <i style={{ left: "35%" }} />
                        </div>
                        <div className="zone-bottom">
                          <span>
                            <span
                              className={
                                "tiny-dot " +
                                (state?.active?.zone === z.id ? "pulse" : "")
                              }
                            />
                            {state?.active?.zone === z.id
                              ? phaseLabel[state!.active!.phase]
                              : z.cooldown
                                ? `Infiltration · ${z.cooldown} s`
                                : "Sonde connectée"}
                          </span>
                          <button
                            onClick={() => {
                              setTarget(z.id);
                              document
                                .getElementById("control-panel")
                                ?.scrollIntoView({
                                  behavior: "smooth",
                                  block: "center",
                                });
                            }}
                          >
                            Gérer <ArrowUpRight size={14} />
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                </section>
                <section className="panel chart-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Le rythme de votre sol</h2>
                      <p>
                        Indices relatifs calibrés · pas une teneur volumique
                      </p>
                    </div>
                    <span className="subtle-pill">Session en cours</span>
                  </div>
                  <div className="chart-legend">
                    <span>
                      <i />
                      Zone 1 · Basilic
                    </span>
                    <span>
                      <i />
                      Zone 2 · Menthe
                    </span>
                  </div>
                  <Chart />
                </section>
                <section className="panel control-panel" id="control-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Un geste, une zone.</h2>
                      <p>Commande manuelle · durée maximale de 10 secondes</p>
                    </div>
                    <span className="control-icon">
                      <SlidersHorizontal size={20} />
                    </span>
                  </div>
                  <div className="control-form">
                    <label>
                      Zone à arroser
                      <select
                        aria-label="Zone à arroser"
                        value={target}
                        onChange={(e) => setTarget(+e.target.value)}
                      >
                        <option value={1}>01 — Basilic</option>
                        <option value={2}>02 — Menthe</option>
                      </select>
                    </label>
                    <label>
                      Durée de l’impulsion
                      <div className="stepper">
                        <button
                          aria-label="Réduire la durée"
                          disabled={duration <= 1}
                          onClick={() => setDuration((d) => d - 1)}
                        >
                          −
                        </button>
                        <b>
                          {duration} <small>secondes</small>
                        </b>
                        <button
                          aria-label="Augmenter la durée"
                          disabled={duration >= 10}
                          onClick={() => setDuration((d) => d + 1)}
                        >
                          +
                        </button>
                      </div>
                    </label>
                  </div>
                  <label className="checkbox-line">
                    <input
                      type="checkbox"
                      checked={conditional}
                      onChange={(e) => setConditional(e.target.checked)}
                    />
                    <span>
                      Arroser seulement si le sol est sec{" "}
                      <small>Indice inférieur à 35 %</small>
                    </span>
                  </label>
                  <div className="nozzle-control">
                    <span>
                      <RotateCcw size={15} />
                      Buse :{" "}
                      {state?.nozzle_zone
                        ? `zone ${state.nozzle_zone}`
                        : "non confirmée"}
                    </span>
                    <button
                      className="outline-button"
                      disabled={
                        busy || !!state?.active || !!state?.emergency || !online
                      }
                      onClick={() => action("/orient", { zone: target })}
                    >
                      Orienter sans arroser <ArrowUpRight size={14} />
                    </button>
                  </div>
                  <div className="control-footer">
                    <span>
                      <ShieldCheck size={16} />
                      {selected?.cooldown
                        ? `Attendre ${selected.cooldown} s d’infiltration`
                        : "Validation de sécurité avant exécution"}
                    </span>
                    <button
                      className="primary-button"
                      disabled={waterDisabled}
                      onClick={() => setConfirm(true)}
                    >
                      <Droplets size={16} />
                      Lancer l’arrosage
                      <ArrowRight size={16} />
                    </button>
                  </div>
                </section>
                <section className="panel activity-preview">
                  <div className="panel-heading">
                    <h2>Dernières nouvelles du jardin</h2>
                    <button
                      className="text-button"
                      onClick={() => setPage("activity")}
                    >
                      Tout voir <ArrowUpRight size={15} />
                    </button>
                  </div>
                  <EventList limit={3} />
                </section>
              </>
            )}
            {page === "activity" && (
              <section className="panel">
                <div className="panel-heading">
                  <div>
                    <h2>Journal de la station</h2>
                    <p>Les 100 derniers événements · stockage SQLite</p>
                  </div>
                  <button className="outline-button" onClick={exportHistory}>
                    <Download size={16} />
                    Exporter CSV
                  </button>
                </div>
                <EventList />
              </section>
            )}
            {page === "scenarios" && (
              <>
                <section className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Le laboratoire de démonstration</h2>
                      <p>
                        {simulation
                          ? "Les changements ci-dessous concernent uniquement le simulateur."
                          : "Mode matériel : les données proviennent exclusivement de l’ESP32."}
                      </p>
                    </div>
                    <FlaskConical size={24} />
                  </div>
                  <div className="scenario-grid">
                    {[
                      {
                        title: "Un sol qui a soif",
                        desc: "Zone 1 sèche à 20 %, zone 2 humide à 70 %.",
                        body: {
                          zone1: 20,
                          zone2: 70,
                          tank_ok: true,
                          sensor1_ok: true,
                          sensor2_ok: true,
                        },
                        icon: Sun,
                      },
                      {
                        title: "Deux plantes hydratées",
                        desc: "Les arrosages conditionnels sont ignorés.",
                        body: {
                          zone1: 65,
                          zone2: 75,
                          tank_ok: true,
                          sensor1_ok: true,
                          sensor2_ok: true,
                        },
                        icon: Leaf,
                      },
                      {
                        title: "Réservoir vide",
                        desc: "Les nouvelles commandes sont refusées. Un cycle actif est interrompu.",
                        body: { tank_ok: false },
                        icon: Droplets,
                      },
                      {
                        title: "Défaut de la sonde 1",
                        desc: "La zone 1 n’est plus autorisée à être arrosée.",
                        body: { sensor1_ok: false },
                        icon: AlertTriangle,
                      },
                    ].map((s) => (
                      <button
                        className="scenario-card"
                        key={s.title}
                        disabled={!simulation || busy}
                        onClick={() => action("/simulation", s.body)}
                      >
                        <s.icon size={26} />
                        <h3>{s.title}</h3>
                        <p>{s.desc}</p>
                        <span>
                          Appliquer le scénario <ArrowUpRight size={16} />
                        </span>
                      </button>
                    ))}
                  </div>
                </section>
                <div className="info-note">
                  <BookOpen size={21} />
                  <p>
                    Démo conseillée : appliquer « Un sol qui a soif », demander
                    les mesures, arroser la zone 1 sous condition, puis demander
                    la même chose pour la zone 2. Terminer par le scénario «
                    Réservoir vide ».
                  </p>
                </div>
              </>
            )}
            {page === "settings" && (
              <>
                {health?.auth_required && (
                  <section className="panel">
                    <div className="panel-heading">
                      <div>
                        <h2>Connexion à la station</h2>
                        <p>
                          La clé opérateur est conservée dans cet onglet
                          uniquement (sessionStorage). La clé Groq utilise le
                          formulaire séparé ci-dessous.
                        </p>
                      </div>
                      <LockKeyhole size={23} />
                    </div>
                    <label className="setting-label">
                      Clé opérateur
                      <input
                        type="password"
                        placeholder="Valeur CLE_OPERATEUR du fichier d’accès — pas gsk_…"
                        value={tokenDraft}
                        onChange={(e) => setTokenDraft(e.target.value)}
                      />
                    </label>
                    <button
                      className="primary-button"
                      disabled={loginBusy}
                      onClick={loginOperator}
                    >
                      {loginBusy ? "Vérification…" : "Enregistrer la clé"}{" "}
                      <Check size={16} />
                    </button>
                    <p className="llm-warning">
                      Étape 1 : ouvre Acces_operateur_Smart Irrigation.txt et copie
                      uniquement la valeur après CLE_OPERATEUR=. Tu peux aussi
                      coller la ligne complète : les caractères d’échappement du
                      copier-coller sont nettoyés automatiquement. Étape 2 :
                      après connexion, saisis ta nouvelle clé Groq dans le
                      formulaire ci-dessous.
                    </p>
                  </section>
                )}
                <section className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Connecter le vrai LLM · Groq</h2>
                      <p>
                        Saisis directement ta clé Groq. Elle reste en mémoire
                        côté serveur et est isolée pour cette session de
                        navigateur.
                      </p>
                    </div>
                    <LockKeyhole size={23} />
                  </div>
                  <div className="info-note">
                    <ShieldCheck size={20} />
                    <p>
                      {llmStatus?.configured
                        ? `LLM configuré : ${llmStatus.model}. ${llmStatus.verified ? "Connexion réelle vérifiée lors de l’activation." : "Configuration par environnement."}`
                        : "Aucune clé active : le chat utilise les intentions locales."}
                    </p>
                  </div>
                  {!health?.direct_groq_setup && !llmStatus?.can_configure && (
                    <p className="llm-warning">
                      Enregistre d’abord ta clé opérateur. Le serveur doit avoir
                      OPERATOR_TOKEN configuré pour autoriser ce formulaire.
                    </p>
                  )}
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      if (llmBusy) return;
                      setLlmBusy(true);
                      try {
                        const r = await api("/llm/configure", {
                          api_key: groqKey.trim(),
                          model: groqModel,
                        });
                        setToast(r.message);
                        setLlmStatus({ ...r, can_configure: true });
                        await refresh();
                      } catch (err) {
                        setToast((err as Error).message);
                      } finally {
                        setGroqKey("");
                        setLlmBusy(false);
                      }
                    }}
                  >
                    <label className="setting-label">
                      Modèle
                      <select
                        aria-label="Modèle Groq"
                        value={groqModel}
                        onChange={(e) => setGroqModel(e.target.value)}
                      >
                        <option value="openai/gpt-oss-120b">
                          GPT-OSS 120B · recommandé
                        </option>
                        <option value="openai/gpt-oss-20b">
                          GPT-OSS 20B · alternative
                        </option>
                      </select>
                    </label>
                    <label className="setting-label">
                      Nouvelle clé API Groq
                      <input
                        aria-label="Nouvelle clé API Groq"
                        type="password"
                        autoComplete="off"
                        spellCheck={false}
                        placeholder="gsk_… — ne pas publier dans le chat"
                        value={groqKey}
                        onChange={(e) => setGroqKey(e.target.value)}
                      />
                    </label>
                    <div className="llm-actions">
                      <button
                        className="primary-button"
                        type="submit"
                        disabled={
                          (!llmStatus?.can_configure &&
                            !health?.direct_groq_setup) ||
                          groqKey.length < 20 ||
                          llmBusy
                        }
                      >
                        {llmBusy
                          ? "Vérification auprès de Groq…"
                          : "Tester et activer le LLM réel"}
                        <ArrowUpRight size={16} />
                      </button>
                      <button
                        className="outline-button"
                        type="button"
                        disabled={!llmStatus?.configured || llmBusy}
                        onClick={async () => {
                          await action("/llm/disconnect");
                          await refresh();
                        }}
                      >
                        Déconnecter Groq
                      </button>
                    </div>
                  </form>
                  <p className="llm-warning">
                    Crée une nouvelle clé si tu en as déjà publié une. Le bouton
                    effectue un véritable appel HTTPS à Groq, qui consomme le
                    quota du compte. La clé disparaît de cette configuration au
                    redémarrage du serveur.
                  </p>
                </section>
                <section className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Contrat de fonctionnement</h2>
                      <p>
                        Paramètres de sécurité non modifiables par le chatbot.
                      </p>
                    </div>
                    <ShieldCheck size={24} />
                  </div>
                  <div className="settings-table">
                    {[
                      [
                        "Mode",
                        simulation ? "Simulation explicite" : "Matériel ESP32",
                      ],
                      [
                        "Interprétation",
                        llmStatus?.configured ||
                        health?.chat_engine === "llm-with-fallback"
                          ? "LLM + validation + repli local"
                          : "Intentions validées · FR / tunisien / Arabizi",
                      ],
                      ["Durée maximale", "10 secondes par impulsion"],
                      ["Seuil de sol sec", "Indice inférieur à 35 %"],
                      ["Temps d’infiltration", "15 secondes par zone"],
                      [
                        "Budget de session",
                        "60 secondes de commandes cumulées",
                      ],
                      ["Péremption télémétrie", "8 secondes"],
                      [
                        "Confirmation matérielle",
                        "Accusé d’exécution ESP32 obligatoire",
                      ],
                      [
                        "Orientation de référence",
                        "Neutre : 90° · Zone 1 : 0° · Zone 2 : 180°",
                      ],
                    ].map(([a, b]) => (
                      <div key={a}>
                        <span>{a}</span>
                        <b>{b}</b>
                      </div>
                    ))}
                  </div>
                </section>
                <div className="info-note">
                  <BookOpen size={22} />
                  <p>
                    Sans clé d’API, le moteur utilise des intentions
                    déterministes. Un connecteur LLM compatible OpenAI peut être
                    activé côté serveur ; ses sorties restent soumises aux mêmes
                    contrôles de sécurité. Les angles et la calibration des
                    sondes doivent être validés sur le prototype avant d’activer
                    la pompe.
                  </p>
                </div>
              </>
            )}
            <footer className="main-footer">
              <span>
                <Sprout size={14} /> Smart Irrigation · Une technologie au service du
                vivant.
              </span>
              <span>ENISo · Projet semestriel 2026 / 2027</span>
            </footer>
          </main>
          <aside className="assistant-panel">
            <div
              className={"chat-resizer" + (resizing ? " active" : "")}
              onPointerDown={startResize}
              title="Glisser pour agrandir ou réduire le chat"
              role="separator"
              aria-orientation="vertical"
            />
            <div className="assistant-heading">
              <span className="assistant-logo">
                <Sprout size={22} />
              </span>
              <div>
                <h2>Votre copilote Smart Irrigation</h2>
                <p>
                  <span className="tiny-dot" />À l’écoute de votre jardin
                </p>
              </div>
              <button
                type="button"
                className="chat-expand-btn"
                onClick={toggleChatExpand}
                title={chatWidth >= 520 ? "Réduire le chat" : "Agrandir le chat"}
                aria-label={chatWidth >= 520 ? "Réduire le chat" : "Agrandir le chat"}
              >
                {chatWidth >= 520 ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
              </button>
              <span className="assistant-version">v1.0</span>
            </div>
            <div className="chat-tabs">
              <button
                className={tab === "live" ? "selected" : ""}
                onClick={() => setTab("live")}
              >
                <MessageSquare size={14} />
                Conversation
              </button>
              <button
                className={tab === "safety" ? "selected" : ""}
                onClick={() => setTab("safety")}
              >
                <ShieldCheck size={14} />
                Sécurité
              </button>
            </div>
            {tab === "live" ? (
              <>
                <div className="chat-notice">
                  <FlaskConical size={15} />
                  <span>
                    {simulation
                      ? "Simulation : aucune pompe réelle n’est activée."
                      : "Matériel : les commandes peuvent activer la pompe."}
                  </span>
                </div>
                <div className="messages">
                  {messages.map((m) => (
                    <div key={m.id} className={"message " + m.role}>
                      {m.role === "assistant" && (
                        <span className="message-avatar">
                          <Sprout size={15} />
                        </span>
                      )}
                      <div>
                        <div className="message-text" dir="auto">
                          {m.text}
                        </div>
                        <span className="message-time">
                          {m.role === "assistant"
                            ? engineCaption(m) + " · "
                            : ""}
                          {m.time}
                        </span>
                        {m.fallbackReason && (
                          <span className="fallback-note" dir="auto">
                            {fallbackCaption(m)}
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                  {sending && (
                    <div className="typing">
                      <span />
                      <span />
                      <span />
                    </div>
                  )}
                  <div ref={chatEnd} />
                </div>
                <div className="chat-bottom">
                  <div className="suggestion-label">
                    UNE IDÉE POUR COMMENCER
                  </div>
                  <div className="suggestions">
                    {[
                      "3slema 9adech s5ana?",
                      "anahi zone eli test7a9 nes9iouha?",
                      "قداش الحرارة؟",
                      "What is the air temperature?",
                    ].map((t) => (
                      <button
                        key={t}
                        disabled={sending}
                        onClick={() => send(t)}
                      >
                        {t}
                        <ArrowUpRight size={12} />
                      </button>
                    ))}
                  </div>
                  <div className="voice-tools">
                    <label>Vocal <select aria-label="Langue vocale" value={voiceHint} disabled={voiceState!=='idle'} onChange={e=>setVoiceHint(e.target.value)}>
                      <option value="auto">Détection automatique</option><option value="tn-Latn">Tounsi → Arabizi</option><option value="tn">تونسي → عربي</option><option value="fr">Français</option><option value="en">English</option>
                    </select></label>
                    <button type="button" aria-label={voiceState==='recording'?'Arrêter le micro':'Enregistrer un message vocal'} disabled={sending || !['idle','recording'].includes(voiceState)} onClick={recordVoice}>
                      {voiceState==='recording'?<Square size={16}/>:<Mic size={16}/>} {voiceState==='recording'?'Arrêter · 30 s max':voiceState==='transcribing'?'Transcription…':voiceState==='permission'?'Autorisation…':'Parler'}</button>
                    <button type="button" disabled={sending || voiceState!=='idle'} onClick={()=>audioInput.current?.click()}>Importer un vocal</button>
                    <input ref={audioInput} type="file" aria-label="Fichier vocal" accept="audio/webm,audio/ogg,audio/wav,audio/mp4,audio/mpeg,.m4a,.mp3" hidden onChange={async e=>{const file=e.target.files?.[0];e.target.value='';if(file && window.confirm('Envoyer ce fichier vocal à Groq pour transcription ? Maximum 30 secondes et 5 Mo.'))await transcribeAudio(file);}}/>
                    <small>Audio → Groq · pas de sauvegarde locale · actions à confirmer</small>
                  </div>
                  {voiceError && <div role="alert" className="voice-notice">{voiceError}{micBlocked && <p><a href={window.location.href} target="_blank" rel="noopener noreferrer">Ouvrir Smart Irrigation dans un nouvel onglet ↗</a><br/><small>« OK » autorise l’envoi à Groq, pas l’accès au micro. La permission du navigateur reste nécessaire.</small></p>}</div>}
                  {voiceDraft && <p className="voice-notice">Transcription modifiable — vérifie les zones et les durées.</p>}
                  {pendingVoice && <div className="voice-confirm" role="status"><strong>Confirmer la demande vocale ?</strong><small>Valable 60 secondes. Le contrôleur revérifie toutes les sécurités.</small><button disabled={sending} onClick={()=>resolveVoice(true)}>Confirmer l’action</button><button disabled={sending} onClick={()=>resolveVoice(false)}>Annuler</button></div>}
                  <form
                    className="composer"
                    onSubmit={(e) => {
                      e.preventDefault();
                      send();
                    }}
                  >
                    <textarea
                      id="chat-input"
                      aria-label="Message à Smart Irrigation"
                      placeholder="Parlez à votre jardin…"
                      maxLength={500}
                      value={draft}
                      onChange={(e) => {setDraft(e.target.value);if(!voiceDraft)setVoiceLanguage(undefined);}}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          send();
                        }
                      }}
                    />
                    <div>
                      <span>FR · EN · عربي · تونسي · Arabizi</span>
                      <button
                        type="submit"
                        aria-label="Envoyer le message"
                        disabled={!draft.trim() || sending}
                      >
                        <Send size={16} />
                      </button>
                    </div>
                  </form>
                  <p className="chat-disclaimer">
                    Langue du message · réponses factuelles · actions validées.
                  </p>
                </div>
              </>
            ) : (
              <div className="safety-content">
                <div className="safety-shield">
                  <ShieldCheck size={38} />
                </div>
                <h3>La sécurité, par conception.</h3>
                <p>
                  Le dialogue propose une action. Le contrôleur décide si elle
                  est autorisée.
                </p>
                {[
                  ["Liaison station", online],
                  ["Réservoir suffisant", !!state?.tank_ok],
                  ["Sonde zone 1 valide", !!state?.zones[0]?.valid],
                  ["Sonde zone 2 valide", !!state?.zones[1]?.valid],
                  ["Verrou désactivé", !state?.emergency],
                ].map(([label, ok]) => (
                  <div className="safety-check" key={String(label)}>
                    <span>{label}</span>
                    {ok ? <Check size={16} /> : <X size={16} color="#bb6350" />}
                  </div>
                ))}
                {!simulation && (
                  <p className="hardware-note">
                    {state?.device_flags.tank_monitored
                      ? "Niveau suivi par flotteur."
                      : "Sans flotteur : niveau confirmé manuellement, non mesuré."}
                    {state?.device_flags.dry_run
                      ? " Essai à sec : sortie pompe désactivée."
                      : ""}
                  </p>
                )}
                <div className="budget">
                  <span>Budget de session</span>
                  <b>{state?.used || 0} / 60 s</b>
                  <div>
                    <i
                      style={{ width: ((state?.used || 0) / 60) * 100 + "%" }}
                    />
                  </div>
                  <small>Durées demandées, pas un volume d’eau mesuré.</small>
                </div>
              </div>
            )}
            <div className="emergency-zone">
              <button disabled={busy || !state} onClick={() => action("/stop")}>
                <Power size={17} />
                Arrêt de sécurité
              </button>
              <small>En matériel, utilisez aussi la coupure physique.</small>
            </div>
          </aside>
        </div>
      </div>
      {toast && (
        <div role="status" className="toast">
          <ShieldCheck size={20} />
          <span>{toast}</span>
          <button
            aria-label="Fermer la notification"
            onClick={() => setToast("")}
          >
            <X size={17} />
          </button>
        </div>
      )}
      {confirm && (
        <div className="modal-backdrop" onClick={() => setConfirm(false)}>
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="confirm-title"
            className="modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-icon">
              <Droplets size={29} />
            </div>
            <h2 id="confirm-title">Un peu d’eau pour la zone {target} ?</h2>
            <p>
              {simulation
                ? "Cette action se déroule dans le simulateur."
                : "Cette commande peut activer votre pompe réelle."}{" "}
              La buse sera orientée vers la zone {target}, puis la pompe sera
              commandée pendant <b>{duration} secondes</b>
              {conditional ? ", uniquement si le sol est sec." : "."}
            </p>
            <div className="modal-actions">
              <button
                className="outline-button"
                onClick={() => setConfirm(false)}
              >
                Annuler
              </button>
              <button
                className="primary-button"
                disabled={busy}
                onClick={async () => {
                  setConfirm(false);
                  await action("/water", {
                    zone: target,
                    duration,
                    conditional,
                  });
                }}
              >
                Confirmer l’arrosage
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
