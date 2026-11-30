"""Real React + local backend regression; no provider or microphone calls."""
import json
from playwright.sync_api import sync_playwright,expect
cases=[
 ('3slema 9adesh skhana?','24.6'),
 ('anehi zouna lezem nes9iwha?','El zone 1 test7a9'),
 ('w thenya?','67%'),
 ('ma tes9ich zone 1','ma bditch 7atta sa9i'),
 ('es9i zone 1 ghodwa','Ma programmeet chay'),
 ('zone 2 rtoubetha combien?','67%'),
 ('قداش سخانة الجو؟','24.6'),
 ('What is the air temperature?','Air temperature'),
]
with sync_playwright() as p:
 b=p.chromium.launch(args=['--no-sandbox']);page=b.new_page(viewport={'width':1512,'height':1150});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:8000');page.wait_for_selector('.zone-card')
 for text,fragment in cases:
  page.get_by_label('Message à Smart Irrigation',exact=True).fill(text);page.get_by_label('Envoyer le message',exact=True).click()
  expect(page.locator('.message.assistant').last).to_contain_text(fragment)
  expect(page.locator('.message.assistant').last.locator('.understanding-panel')).to_have_count(0)
 expect(page.locator('.understanding-panel')).to_have_count(0)
 page.screenshot(path='artifacts/derja-engine.png',full_page=True)
 assert not errors,errors;b.close()
 print(json.dumps({'status':'PASS','messages':len(cases),'checks':['orthographic aliases','advice no action','read-only follow-up','negation','unsupported scheduling','French code mixing','Arabic script','English switch','technical details hidden from chat'],'provider':'local rules; not a live LLM test','js_errors':errors},ensure_ascii=False,indent=2))
