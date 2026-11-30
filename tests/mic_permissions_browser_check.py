"""Permission-denied recovery, file upload and exact user wording. No Groq call."""
import json
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as p:
 b=p.chromium.launch(args=['--no-sandbox']);page=b.new_page(viewport={'width':1450,'height':1100});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
 page.add_init_script("Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async()=>{throw new DOMException('Permission denied','NotAllowedError')}}});")
 page.route('**/api/voice/transcribe?*',lambda route:route.fulfill(json={'text':'anahi zone eli test7a9 nes9iouha?','language':'aeb-Latn','review_required':False}))
 page.goto('http://127.0.0.1:8000');page.wait_for_selector('.zone-card')
 for text,fragment in [('3slema 9adech s5ana?','24.6'),('anahi zone eli test7a9 nes9iouha?','El zone 1 test7a9')]:
  page.get_by_label('Message à Smart Irrigation').fill(text);page.get_by_label('Envoyer le message',exact=True).click();expect(page.locator('.message.assistant').last).to_contain_text(fragment)
 page.get_by_label('Enregistrer un message vocal',exact=True).click()
 expect(page.get_by_role('alert')).to_contain_text('Accès micro refusé')
 expect(page.get_by_role('link',name='Ouvrir Smart Irrigation dans un nouvel onglet')).to_have_attribute('target','_blank')
 page.get_by_label('Fichier vocal',exact=True).set_input_files({'name':'voice.wav','mimeType':'audio/wav','buffer':b'RIFF'+b'0'*100})
 expect(page.locator('.message.assistant').last).to_contain_text('Ma chaghalt 7atta pompe')
 expect(page.get_by_role('alert')).to_have_count(0)
 page.screenshot(path='artifacts/derja-recovery.png',full_page=True)
 assert not errors,errors;b.close()
 print(json.dumps({'status':'PASS','checks':['exact temperature wording','exact advice wording','permission denied recovery','new tab link','audio file upload mocked transcription'],'real_microphone':False,'real_Groq':False,'js_errors':errors},indent=2))
