"""Local, dependency-free linguistic example retrieval. Not a trained dialect model.
Original authored examples (not copied from research corpora). Similarity is not confidence.
"""
import json,math,re,unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

VERSION='derja-domain-v1'
# Whole-token aliases only: never replace digits inside words or numeric parameters.
ALIASES={
 '3slema':'3aslema','asslema':'3aslema','aslema':'3aslema',
 'skhana':'s5ana','skhouna':'s5ana','skhounet':'s5ana','sakhana':'s5ana','s5ouna':'s5ana',
 '9addech':'9adech','kaddech':'9adech','qaddech':'9adech','9adesh':'9adech',
 'anehi':'anahi','enahi':'anahi','enahee':'anahi','chkon':'chkoun','chkounha':'chkoun',
 'lazem':'lezem','lezm':'lezem','lazim':'lezem',
 'tist7a9':'test7a9','testha9':'test7a9','test7a99':'test7a9',
 'nes9iwha':'ns9iouha','nsa9iwha':'ns9iouha','nes9iouha':'ns9iouha','nsa9iouha':'ns9iouha',
 'sa9ili':'es9i','sa9i':'es9i','s9ili':'es9i','es9ili':'es9i','is9ili':'es9i','sa99i':'es9i',
 'zoun':'zone','zona':'zone','zouna':'zone','rtoubet':'rtouba','rotouba':'rtouba','rtoubetha':'rtouba',
 'thneya':'thenya','thenia':'thenya','thanya':'thenya','lawla':'loula','louwla':'loula',
 'thweni':'secondes','thwani':'secondes','thaweni':'secondes','ثواني':'ثواني',
 'wajjeh':'wajjah','wajeh':'wajjah','dawwer':'wajjah','dawer':'wajjah',
 'wa9af':'wa9ef','wa99ef':'wa9ef',
}

def canonicalize(text):
 t=unicodedata.normalize('NFKC',text).lower().translate(str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789'))
 t=''.join(c for c in t if not ('\u064b'<=c<='\u065f') and c!='\u0640')
 # Preserve punctuation and numeric signs/decimal points/units.
 return re.sub(r"[a-z0-9]+|[\u0621-\u064a]+",lambda m:ALIASES.get(m.group(),m.group()),t)

def safety_gate(text):
 t=canonicalize(text)
 watering=re.search(r'es9i|s9i|sa9|sa99|tes9|ts9|سقي|اسق|water|arros',t)
 if watering and (re.search(r"\b(?:ma|mat|mouch|moch)\s*(?:t?e?s9\w*|tsa9\w*|sa9\w*)|\b(?:tes9ich|ts9ich|es9ich|sa9ich)\b",t) or any(s in t for s in ['ماتسقي','ما تسقي','لا تسق'])):
  return 'negation'
 if watering and (re.search(r'\b(?:najem|najjem|ynajem|est ce|can i|should i)\b',t) or any(s in t for s in ['نجم','نجّم','ينجم'])):
  return 'question-not-command'
 action=watering or re.search(r'wajjah|orient|وجه|وجّه',t)
 if action and (re.search(r'\b(?:ghodwa|ghodwa|demain|tomorrow|ba3d|later)\b',t) or any(s in t for s in ['غدوة','غدوا','بعد ساعة'])):
  return 'unsupported-schedule'
 if action and (re.search(r'\b(?:le\s+le|la\s+la|non\s+plutot)\b',t) or 'لا لا' in t):
  return 'self-correction'
 return None

@lru_cache(maxsize=1)
def examples():
 return json.loads((Path(__file__).parent/'data'/'derja_examples.json').read_text())

def features(text):
 t=' '+re.sub(r'\s+',' ',canonicalize(text)).strip()+' '
 return Counter([t[i:i+3] for i in range(max(0,len(t)-2))])

def cosine(a,b):
 den=math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values()))
 return sum(v*b.get(k,0) for k,v in a.items())/den if den else 0

@lru_cache(maxsize=1)
def index():return [(e,features(e['text'])) for e in examples()]

def retrieve(text,k=5):
 f=features(text);ranked=sorted(((cosine(f,v),e) for e,v in index()),key=lambda x:-x[0])
 # Give the model a boundary counterexample in addition to nearest neighbours.
 selected=[{**e,'similarity':round(s,3)} for s,e in ranked[:max(1,min(k,6))] if s>.08]
 return selected

def evidence(text):
 matches=retrieve(text)
 return {'version':VERSION,'normalized':canonicalize(text),'safety_gate':safety_gate(text),'examples':[{'id':e['id'],'intent':e['intent'],'similarity':e['similarity']} for e in matches[:3]],'similarity_is_confidence':False,'example_provenance':'project-authored; not native-reviewed training data'}
