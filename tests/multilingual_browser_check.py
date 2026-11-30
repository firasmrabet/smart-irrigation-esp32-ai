"""Verify per-turn language switching in the real React UI, without an API key."""
from playwright.sync_api import sync_playwright,expect
import json
cases=[('Quelle est la température ?','Température de l’air'),('What is the air temperature?','Air temperature'),('قداش الحرارة؟','حرارة الجوّ'),('ما هي درجة حرارة الهواء؟','درجة حرارة الهواء'),('9adech skhouna?','S5anet el jaw'),('Quelle est la température ?','Température de l’air')]
with sync_playwright() as p:
 b=p.chromium.launch(args=['--no-sandbox']);page=b.new_page(viewport={'width':1512,'height':1100})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:8000');page.wait_for_selector('.zone-card')
 for text,expected in cases:
  page.get_by_label('Message à Smart Irrigation').fill(text);page.get_by_label('Envoyer le message').click()
  expect(page.locator('.message.assistant').last).to_contain_text(expected)
  expect(page.locator('.message.assistant').last).to_contain_text('24.6')
 page.screenshot(path='artifacts/multilingual-chat.png',full_page=True)
 assert not errors,errors
 b.close()
 print(json.dumps({'status':'PASS','sequence':['fr','en','ar-TN','ar','aeb-Latn','fr'],'temperature_source_checked':24.6,'provider':'local fallback only for this browser test','js_errors':errors},ensure_ascii=False,indent=2))
