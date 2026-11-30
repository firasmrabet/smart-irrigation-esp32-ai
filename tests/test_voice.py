import importlib,pytest
from fastapi.testclient import TestClient

@pytest.fixture
def station(tmp_path,monkeypatch):
    monkeypatch.setenv('DEVICE_MODE','simulation');monkeypatch.setenv('DIRECT_GROQ_SETUP','0');monkeypatch.setenv('OPERATOR_TOKEN','');monkeypatch.setenv('CHAT_PROVIDER','rules');monkeypatch.setenv('DB_PATH',str(tmp_path/'voice.sqlite3'))
    from backend import main as m
    importlib.reload(m)
    with TestClient(m.app) as c:yield c,m

@pytest.mark.parametrize('text',[
'3aslema n7eb n9is s5ana w 9oli chkounha zone eli lezm ns9iouha',
'3asslema n7eb n9is s5ana w chkoun zone lazemen ns9i',
'Which zone needs watering and what is the temperature?',
'Quelle zone faut arroser et quelle température ?',
])
def test_compound(station,text):
    c,m=station;r=c.post('/api/chat',json={'message':text}).json()
    assert r['intent']=='overview';assert '24.6' in r['reply'];assert r['facts']['dry_zones']==[1];assert m.ctrl.active is None

def test_arabizi_style(station):
    c,m=station;r=c.post('/api/chat',json={'message':'3aslema n7eb n9is s5ana w 9oli chkounha zone eli lezm ns9iouha'}).json()
    assert r['language']=='aeb-Latn';assert '3aslema!' in r['reply'];assert 'Ma chaghalt 7atta pompe' in r['reply'];assert '67%' in r['reply']

@pytest.mark.parametrize('message',['Water zone 1 for 2 seconds','Oriente la buse vers zone 2'])
def test_voice_confirm_once(station,message):
    c,m=station;r=c.post('/api/chat',json={'message':message,'input_source':'voice'}).json()
    assert r['confirmation']['id'];assert m.ctrl.active is None
    body={'id':r['confirmation']['id']};confirmed=c.post('/api/voice/confirm',json=body)
    assert confirmed.status_code==200;assert confirmed.json()['facts']['zone'] in (1,2)
    assert c.post('/api/voice/confirm',json=body).status_code==410

def test_cancel_and_expiry(station):
    c,m=station
    def ask():return c.post('/api/chat',json={'message':'Water zone 1 for 2 seconds','input_source':'voice'}).json()['confirmation']['id']
    cid=ask();c.post('/api/voice/cancel',json={'id':cid});assert c.post('/api/voice/confirm',json={'id':cid}).status_code==410
    cid=ask();m._pending_voice[cid]['expires_at']=0;assert c.post('/api/voice/confirm',json={'id':cid}).status_code==410
    assert m.ctrl.active is None

def test_voice_revalidates_tank(station):
    c,m=station;cid=c.post('/api/chat',json={'message':'Water zone 1 for 2 seconds','input_source':'voice'}).json()['confirmation']['id']
    m.ctrl.tank_ok=False;r=c.post('/api/voice/confirm',json={'id':cid}).json();assert 'Refused' in r['reply'] or 'reservoir' in r['reply'] or 'tank' in r['reply'];assert m.ctrl.active is None

def test_voice_read_only_language(station):
    c,m=station;r=c.post('/api/chat',json={'message':'ما هي درجة الحرارة','input_source':'voice','response_language':'aeb-Latn'}).json()
    assert r['language']=='aeb-Latn';assert 'S5anet' in r['reply'];assert not r.get('confirmation');assert m.ctrl.active is None

def test_missing_key(station):
    c,m=station;assert c.post('/api/voice/transcribe',content=b'x'*100,headers={'Content-Type':'audio/wav'}).status_code==409

@pytest.mark.parametrize('case,expected',[('ok',200),('silent',422),('long',422),('empty',422),('bad_type',415),('oversize',413),('uncertain',200)])
def test_transcribe_mock(station,monkeypatch,case,expected):
    c,m=station
    monkeypatch.setattr(m.llm_runtime,'settings',lambda _: {'enabled':True,'key':'test-only','base':'https://api.groq.com/openai/v1'})
    from backend import voice
    class R:
        status_code=200
        def json(self):return {'text':'' if case=='empty' else 'قداش الحرارة','language':'arabic','duration':40 if case=='long' else 3,'segments':[{'no_speech_prob':.99 if case=='silent' else .01,'avg_logprob':-2 if case=='uncertain' else -.1}]}
    class Client:
        def __init__(self,*a,**k):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*a):pass
        async def post(self,url,**kw):
            assert url.endswith('/audio/transcriptions');assert kw['data']['model']=='whisper-large-v3';assert kw['data']['language']=='ar';return R()
    monkeypatch.setattr(voice.httpx,'AsyncClient',Client)
    data=b'RIFF'+b'0'*96 if case!='oversize' else b'RIFF'+b'0'*(5*1024*1024)
    r=c.post('/api/voice/transcribe?hint=tn-Latn',content=data,headers={'Content-Type':'text/plain' if case=='bad_type' else 'audio/wav'})
    assert r.status_code==expected,r.text
    if expected==200:assert r.json()['language']=='aeb-Latn';assert r.json()['audio_stored'] is False;assert r.json()['review_required']==(case=='uncertain')

@pytest.mark.parametrize('text',[
'anahi zone eli test7a9 nes9iouha?',
'anehi zone eli tist7a9 nsa9iwha?',
'enahi zone lezem nes9i?',
'شنيا الزون الي تستحق نسقيوها؟',
'اناهي zone تستحق السقي؟',
])
def test_user_derja_advice(station,text):
    c,m=station;r=c.post('/api/chat',json={'message':text}).json()
    assert r['intent']=='recommend',r
    assert r['facts']['dry_zones']==[1];assert m.ctrl.active is None
    assert r['language'] in ('ar-TN','aeb-Latn')

def test_user_temperature_greeting(station):
    c,m=station;r=c.post('/api/chat',json={'message':'3slema 9adech s5ana?'}).json()
    assert r['intent']=='temperature';assert r['language']=='aeb-Latn';assert '24.6' in r['reply']

@pytest.mark.parametrize('content',[
'{"intent":"recommend","zone":null,"duration":null,"conditional":null,"message":null}',
'```json\n{"intent":"recommend","zone":null,"duration":3,"conditional":false,"message":null}\n```',
])
def test_compatible_json_defaults(content):
    from backend.language import decode_intent
    r=decode_intent(content);assert r['intent']=='recommend';assert r['duration']==3;assert r['conditional'] is False

def test_no_repair_of_dangerous_output():
    from backend.language import decode_intent
    for content in ['{"intent":"water","zone":3}','{"intent":"water","zone":1,"duration":100}','not json']:
        with pytest.raises(ValueError):decode_intent(content)
