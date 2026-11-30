"""Ephemeral Groq speech-to-text, with bounded in-memory uploads and no audio logging."""
import math,re
import httpx
from fastapi import HTTPException,Request
from .responses import detect_locale
MAX_AUDIO=5*1024*1024
MODEL='whisper-large-v3'
HINTS={'auto':None,'tn':'ar','tn-Latn':'ar','fr':'fr','en':'en'}

async def transcribe(request:Request,cfg:dict,hint='auto'):
    if hint not in HINTS:raise HTTPException(422,'Langue vocale non prise en charge.')
    if not cfg['enabled'] or not cfg['key'] or 'api.groq.com' not in cfg['base']:
        raise HTTPException(409,'Active une clé Groq dans Configuration pour utiliser le micro.')
    mime=request.headers.get('content-type','').split(';')[0].strip().lower()
    types={'audio/webm':('webm',b'\x1aE\xdf\xa3'),'audio/ogg':('ogg',b'OggS'),'audio/wav':('wav',b'RIFF'),'audio/x-wav':('wav',b'RIFF'),'audio/mp4':('m4a',None),'audio/mpeg':('mp3',None)}
    if mime not in types:raise HTTPException(415,'Format audio non pris en charge. Utilise WebM, Ogg, WAV, M4A ou MP3.')
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>MAX_AUDIO:raise HTTPException(413,'Enregistrement trop volumineux (maximum 5 Mo).')
        raw.extend(chunk)
    if len(raw)<44:raise HTTPException(422,'Enregistrement vide ou trop court.')
    ext,magic=types[mime]
    if magic and not raw.startswith(magic):raise HTTPException(415,'Le contenu ne correspond pas au format audio déclaré.')
    if mime=='audio/mp4' and bytes(raw[4:8])!=b'ftyp':raise HTTPException(415,'Conteneur M4A invalide.')
    if mime=='audio/mpeg' and not (raw.startswith(b'ID3') or raw[0]==255):raise HTTPException(415,'Contenu MP3 invalide.')
    data={'model':MODEL,'response_format':'verbose_json','temperature':'0'}
    if HINTS[hint]:data['language']=HINTS[hint]
    if hint in ('tn','tn-Latn'):data['prompt']='دارجة تونسية مع français و English. سخانة الجو، رطوبة التراب، الزون لولة، الزون الثانية، الحبق، النعناع، بومبة، تيو. ما تسقيش، كان التراب ناشف، ثلاثة ثواني. Transcrire les mots entendus sans traduire.'
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(45,connect=5)) as client:
            r=await client.post('https://api.groq.com/openai/v1/audio/transcriptions',headers={'Authorization':'Bearer '+cfg['key']},data=data,files={'file':('recording.'+ext,bytes(raw),mime)})
            if r.status_code==429:raise HTTPException(429,'Quota vocal Groq atteint. Attends avant de réessayer.')
            if r.status_code in (401,403):raise HTTPException(400,'Groq refuse la clé pour la transcription. Vérifie ta configuration.')
            if r.status_code>=400:raise HTTPException(502,'Le service vocal a refusé cet audio. Réessaie avec un enregistrement court et clair.')
            result=r.json()
    except httpx.TimeoutException:raise HTTPException(504,'La transcription a dépassé le délai. Réessaie avec un message plus court.') from None
    except httpx.HTTPError:raise HTTPException(502,'Le service de transcription est inaccessible.') from None
    except ValueError:raise HTTPException(502,'Réponse de transcription invalide.') from None
    text=result.get('text','')
    if not isinstance(text,str) or not text.strip():raise HTTPException(422,'Aucune parole reconnue. Réessaie en parlant près du micro.')
    text=text.strip()
    if len(text)>500:raise HTTPException(422,'Message vocal trop long. Limite-toi à une demande courte.')
    if re.search(r'gsk_[A-Za-z0-9_-]{15,}',text):raise HTTPException(422,'Ne dicte pas de clé API dans le micro.')
    duration=result.get('duration')
    try:
        if duration is not None and (not math.isfinite(float(duration)) or not 0<float(duration)<=35):raise HTTPException(422,'Enregistre un message vocal de 30 secondes maximum.')
    except (TypeError,ValueError):raise HTTPException(502,'Durée de transcription invalide.') from None
    segments=result.get('segments') or []
    if not isinstance(segments,list):raise HTTPException(502,'Métadonnées vocales invalides.')
    try:
        scores=[(float(s.get('no_speech_prob',0)),float(s.get('avg_logprob',0))) for s in segments if isinstance(s,dict)]
        if len(scores)!=len(segments) or any(not math.isfinite(v) for pair in scores for v in pair):raise ValueError()
    except (TypeError,ValueError):raise HTTPException(502,'Métadonnées vocales invalides.') from None
    if scores and all(no_speech>=.6 for no_speech,_ in scores):raise HTTPException(422,'Silence ou parole trop incertaine. Aucun ordre exécuté.')
    uncertain=not scores or any(logprob < -1 or no_speech >= .35 for no_speech,logprob in scores)
    language={'tn':'ar-TN','tn-Latn':'aeb-Latn','fr':'fr','en':'en'}.get(hint)
    if not language:
        language=detect_locale(text)
        provider_lang=str(result.get('language','')).lower()
        if provider_lang in ('english','en'):language='en'
        elif provider_lang in ('french','fr'):language='fr'
    return {'text':text,'language':language,'input_source':'voice','review_required':uncertain,'model':MODEL,'duration':duration,'audio_stored':False}
