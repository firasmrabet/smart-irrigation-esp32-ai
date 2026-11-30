"""Domain regression, not an estimate of general Tunisian competence."""
import importlib,json,pytest
from fastapi.testclient import TestClient
from backend.derja import canonicalize,retrieve,safety_gate,examples
from backend.core import interpret

@pytest.fixture
def station(tmp_path,monkeypatch):
 monkeypatch.setenv('DEVICE_MODE','simulation');monkeypatch.setenv('DIRECT_GROQ_SETUP','0');monkeypatch.setenv('OPERATOR_TOKEN','');monkeypatch.setenv('CHAT_PROVIDER','rules');monkeypatch.setenv('DB_PATH',str(tmp_path/'derja.sqlite3'))
 from backend import main as m
 importlib.reload(m)
 with TestClient(m.app) as c:yield c,m

@pytest.mark.parametrize('text,intent',[
 ('قداش سخانة الجو؟','temperature'),('3slema 9adesh skhana?','temperature'),('9addech s5ouna?','temperature'),
 ('zone 2 rtoubetha combien?','status'),('قداش رطوبة الجو؟','temperature'),
 ('enahi zouna lezm nes9iwha?','recommend'),('chkoun torbetha nechfa?','recommend'),
 ('اناهي نبتة ترابها ناشف؟','recommend'),('9adech skhana w anahi zone nechfa?','overview'),
 ('sa9ili basilic 3 thweni ken nechfa','water'),('اسقي الحبق ثلاثة ثواني كان ترابها ناشف','water'),
 ('wajjeh el tuyau lel zone 2 sans pompe','orient'),('سكر البومبة توة','stop'),
 ('ma tes9ich zone 1','clarify'),('mat sa9ich el menthe','clarify'),
 ('najem nes9i zone 1?','clarify'),('es9i zone 1 ghodwa','clarify'),
 ('es9i zone 1 le le zone 2','clarify'),('es9i zone 1 30 secondes','water'),
])
def test_parser(text,intent):assert interpret(text)['intent']==intent

@pytest.mark.parametrize('text,reason',[
 ('ma tes9ich zone 1','negation'),('najem nes9i zone 1?','question-not-command'),
 ('es9i zone 1 ghodwa','unsupported-schedule'),('es9i zone 1 le le zone 2','self-correction')])
def test_safe_replies(station,text,reason):
 c,m=station;r=c.post('/api/chat',json={'message':text,'context_language':'aeb-Latn'}).json()
 assert r['intent']=='clarify';assert r['reply'];assert 'SAFE:' not in r['reply'];assert m.ctrl.active is None
 assert r['understanding']['safety_gate']==reason

@pytest.mark.parametrize('text',['es9i zone 1 30 secondes','es9i zone 1 3 minutes','es9i zone 3','ma tes9ich zone 1','najem nes9i zone 1?'])
def test_no_action(station,text):
 c,m=station;c.post('/api/chat',json={'message':text});assert m.ctrl.active is None

@pytest.mark.parametrize('topic',['status','recommend','overview'])
def test_readonly_context(station,topic):
 c,m=station;r=c.post('/api/chat',json={'message':'w thenya?','context_intent':topic,'context_zone':1,'context_language':'aeb-Latn'}).json()
 assert r['intent']=='status';assert r['facts']['zones'][0]['zone']==2;assert m.ctrl.active is None

def test_retrieval_is_not_execution(station):
 c,m=station;r=c.post('/api/chat',json={'message':'ma tes9ich zone 1'}).json()
 assert r['understanding']['similarity_is_confidence'] is False;assert m.ctrl.active is None
 assert 1<=len(r['understanding']['examples'])<=3

def test_aliases_preserve_values():
 assert canonicalize('sa9ili zone 2 7.5 thweni')=='es9i zone 2 7.5 secondes'
 assert canonicalize('es9i zone 1 -3 secondes')=='es9i zone 1 -3 secondes'
 assert canonicalize('zone ٢ ٣ ثواني')=='zone 2 3 ثواني'

def test_unique_original_examples():
 data=examples();assert len({x['id'] for x in data})==len(data);assert len({x['text'] for x in data})==len(data)
 assert retrieve('anahi zone eli test7a9 nes9iouha?')[0]['intent']=='recommend'

def test_retrieved_examples_reach_llm(monkeypatch):
 import backend.language as lang
 seen={}
 class R:
  def raise_for_status(self):pass
  def json(self):return {'choices':[{'message':{'content':json.dumps({'intent':'temperature','duration':3,'conditional':False,'zone':None,'message':None})}}]}
 class Client:
  def __init__(self,*a,**kw):pass
  async def __aenter__(self):return self
  async def __aexit__(self,*a):pass
  async def post(self,*a,**kw):seen.update(kw);return R()
 monkeypatch.setattr(lang.httpx,'AsyncClient',Client)
 import asyncio
 parsed,engine=asyncio.run(lang.extract('3slema 9adech s5ana?',config={'enabled':True,'key':'fixture-only','base':'https://api.groq.com/openai/v1','model':'openai/gpt-oss-120b'},topic='status'))
 prompt=json.loads(seen['json']['messages'][1]['content'])
 assert prompt['retrieved_demonstrations'];assert prompt['previous_topic']=='status';assert prompt['text'].startswith('3slema')
 assert seen['json']['response_format']['json_schema']['strict'] is True
 assert engine=='llm-validated';assert parsed['intent']=='temperature'

def test_model_cannot_change_explicit_duration(station,monkeypatch):
 c,m=station
 async def fake(*args,**kwargs):return {'intent':'water','zone':1,'duration':3,'conditional':False},'llm-validated'
 monkeypatch.setattr(m,'extract',fake)
 r=c.post('/api/chat',json={'message':'es9i zone 1 5 secondes'}).json()
 assert r['facts']['duration']==5;assert r['fallback_reason']=='semantic_conflict'
