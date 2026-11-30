"""Browser recorder fixture + mocked transcription; never calls Groq."""
from playwright.sync_api import sync_playwright,expect
import json
with sync_playwright() as p:
 b=p.chromium.launch(args=['--no-sandbox']);page=b.new_page(viewport={'width':1512,'height':1100});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
 page.add_init_script('''
 Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:async()=>({getTracks:()=>[{stop(){}}]})}});
 window.MediaRecorder=class {static isTypeSupported(){return true} constructor(){this.mimeType='audio/webm';this.state='inactive'}start(){this.state='recording'}stop(){this.state='inactive';this.ondataavailable({data:new Blob(['fixture audio'])});this.onstop()}};
 ''')
 responses=iter([
 {'text':'3aslema n7eb n9is s5ana w 9oli chkounha zone eli lezm ns9iouha','language':'aeb-Latn','review_required':False},
 {'text':'Water zone 1 for 2 seconds','language':'en','review_required':False},
 {'text':'Quelle est la température ?','language':'fr','review_required':True}
 ])
 page.route('**/api/voice/transcribe?*',lambda route:route.fulfill(json=next(responses)))
 page.goto('http://127.0.0.1:8000');page.wait_for_selector('.zone-card')
 def record():
  page.get_by_label('Enregistrer un message vocal',exact=True).click();page.get_by_label('Arrêter le micro',exact=True).click()
 record();expect(page.locator('.message.assistant').last).to_contain_text('Ma chaghalt 7atta pompe');expect(page.locator('.message.assistant').last).to_contain_text('24.6')
 record();expect(page.get_by_text('Confirmer la demande vocale ?',exact=True)).to_be_visible();page.get_by_role('button',name='Confirmer l’action',exact=True).click();expect(page.locator('.message.assistant').last).to_contain_text('Simulation started')
 record();expect(page.get_by_label('Message à Smart Irrigation')).to_have_value('Quelle est la température ?');expect(page.get_by_role('alert')).to_contain_text('incertaine')
 page.get_by_label('Envoyer le message',exact=True).click();expect(page.locator('.message.assistant').last).to_contain_text('Température de l’air')
 page.screenshot(path='artifacts/voice-chat.png',full_page=True);assert not errors,errors;b.close()
 print(json.dumps({'status':'PASS','checks':['recorder lifecycle fixture','compound Arabizi read-only auto-submit','voice action confirmation','uncertain transcript review','French switch'],'real_microphone':False,'real_Groq':False,'js_errors':errors},indent=2))
