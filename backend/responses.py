"""Per-turn language selection and factual, reviewed response templates.
No model-generated text is used to report telemetry or execution results.
"""

import re, unicodedata

LOCALES = ("fr", "en", "ar", "ar-TN", "aeb-Latn")


def detect_locale(text, previous=None):
    t = unicodedata.normalize("NFKC", text).lower()
    if re.search(
        r"(?:answer|reply|respond)\s+(?:to me\s+)?in english|(?:reponds|réponds).*en anglais",
        t,
    ):
        return "en"
    if re.search(
        r"(?:answer|reply|respond).*in french|(?:reponds|réponds).*en fran[cç]ais", t
    ):
        return "fr"
    if any(x in t for x in ["جاوبني بالتونسي", "احكي بالتونسي", "بالتونسي"]):
        return "ar-TN"
    if any(x in t for x in ["بالعربية الفصحى", "باللغة العربية"]):
        return "ar"
    arabic = re.findall(r"[\u0621-\u064a]+", t)
    if arabic:
        tunisian = [
            "اناهي", "أناهي", "انهي", "نسقيوها",
            "قداش",
            "شنوة",
            "شنوّة",
            "شنية",
            "شنيا",
            "برشا",
            "توة",
            "توّا",
            "توا",
            "الزوز",
            "البومبة",
            "التيّو",
            "التراب",
            "الزون",
            "اسقيلي",
            "نحب",
            "ماهيش",
            "باش",
            "متاع",
            "اسقيلي",
            "عطيني",
            "اعطيني",
            "كفاش",
            "كيفاش",
            "شنوما",
            "ناشفة",
            "ناشف",
            "هاذي",
            "هاذم",
            "لولة",
            "السخانة",
            "طفي",
            "وقفلي",
            "حبق",
        ]
        return "ar-TN" if any(w in t for w in tunisian) else "ar"
    words = re.findall(r"[a-zà-ÿ0-9']+", t)
    arabizi = {
        "aslema",
        "bahi", "behi", "chnou", "chno", "chna3mlou", "chna3mou",
        "na3mou", "na3mlou", "nes9iou", "nes9iw", "nsa9iw", "ns9iw",
        "taw", "tawa", "twa", "wela", "wella",
        "3aslema",
        "3asslema",
        "chkounha",
        "anahi", "anehi", "enahi", "test7a9", "nes9iouha", "3slema",
        "ns9iouha",
        "n9is",
        "lezm",
        "9adech",
        "9addech",
        "kifech",
        "chnowa",
        "chnoua",
        "es9i",
        "s9i",
        "is9i",
        "es9iha",
        "sa9i",
        "wa9ef",
        "wa9efha",
        "loula",
        "thenya",
        "thenia",
        "nheb",
        "n7eb",
        "skhouna",
        "s5ana",
        "ken",
        "3tini",
        "a3tini",
        "rطouba",
        "nashfa",
        "nechfa",
    }
    if set(words) & arabizi:
        return "aeb-Latn"
    fr = {
        "quel",
        "quelle",
        "quels",
        "quelles",
        "est",
        "des",
        "les",
        "le",
        "la",
        "du",
        "de",
        "arrose",
        "arroser",
        "arrosage",
        "seche",
        "sèche",
        "humidité",
        "humidite",
        "température",
        "donne",
        "bonjour",
        "salut",
        "deux",
        "état",
        "etat",
        "oriente",
        "tourne",
        "pompe",
        "si",
        "elle",
        "en",
        "secondes",
        "merci",
        "pourquoi",
        "comment",
    }
    en = {
        "what",
        "whats",
        "what's",
        "how",
        "are",
        "is",
        "the",
        "both",
        "zones",
        "water",
        "watering",
        "dry",
        "moisture",
        "humidity",
        "give",
        "show",
        "hello",
        "hi",
        "thanks",
        "please",
        "if",
        "it",
        "seconds",
        "second",
        "turn",
        "rotate",
        "nozzle",
        "status",
        "soil",
        "tell",
        "english",
        "and",
        "of",
        "dryness",
        "why",
    }
    f = sum(w in fr for w in words)
    e = sum(w in en for w in words)
    if e > f:
        return "en"
    if f > e:
        return "fr"
    return previous if previous in LOCALES else "fr"


# Locale order is explicit; all values interpolated are server-side facts.
TEXT = {
    "help": [
        "Je peux consulter les mesures, orienter la buse, arroser une seule zone pendant 1 à 10 secondes et arrêter la pompe. Exemple : « Arrose la zone 1 pendant 3 secondes si elle est sèche ». Je ne connais que les données de cette station ; je demande une précision si nécessaire.",
        "I can read measurements, point the nozzle, water one zone for 1–10 seconds, and stop the pump. Example: “Water zone 1 for 3 seconds if it is dry.” I only know this station’s data and ask for clarification when needed.",
        "يمكنني عرض القياسات وتوجيه الفوهة وري منطقة واحدة لمدة من ثانية إلى 10 ثوان وإيقاف المضخة. مثال: «اسق المنطقة 1 لمدة 3 ثوان إذا كانت جافة». أعتمد فقط على بيانات هذه المحطة وأطلب التوضيح عند الحاجة.",
        "نجم نعطيك القياسات، نوجّه التيّو، نسقي زون وحدة من ثانية لـ10 ثواني ونوقّف البومبة. مثلاً: «اسقيلي الزون لولة 3 ثواني كان ترابها ناشف». نعتمد كان على معطيات المحطّة، وكان الطلب موش واضح نسألك.",
        "Najjem na3tik les mesures, nwajjah ettuyau, nes9i zone wa7da men 1 l 10 secondes w nwa9ef el pompe. Exemple: « es9i zone 1 3 s ken nechfa ». Nesta3mel ken ma3loumet el station; ken el talab mouch wadha7 nes2lek.",
    ],
    "clarify": [
        "Aucune action exécutée. Précise une seule zone (1 ou 2) et, pour arroser, une durée de 1 à 10 secondes. Souhaites-tu consulter les mesures, orienter la buse ou arroser ?",
        "No action was executed. Specify one zone (1 or 2) and, for watering, a duration of 1–10 seconds. Do you want measurements, nozzle positioning, or watering?",
        "لم يُنفّذ أي إجراء. حدّد منطقة واحدة (1 أو 2)، وللري مدة من ثانية إلى 10 ثوان. هل تريد عرض القياسات أم توجيه الفوهة أم الري؟",
        "ما تنفّذ حتى إجراء. حدّد زون وحدة: 1 وإلا 2، وللسقي حدّد مدّة من ثانية لـ10 ثواني. تحب القياسات، توجيه التيّو وإلا السقي؟",
        "Ma tsar 7atta action. 7added zone wa7da: 1 walla 2, w lel sa9i modda men 1 l 10 secondes. T7eb les mesures, twajjah ettuyau walla tes9i?",
    ],
    "secret": [
        "Ne saisis pas de clé API dans le chat. Utilise Configuration et révoque toute clé publiée.",
        "Do not paste an API key into the chat. Use Settings and revoke any exposed key.",
        "لا ترسل مفتاح API في المحادثة. استخدم الإعدادات وألغِ أي مفتاح نُشر.",
        "ما تحطّش مفتاح API في الشات. حطّو في الإعدادات وفسّخ أي مفتاح نشرتو.",
        "Ma t7ottch cle API fel chat. Esta3mel Configuration w revoke ay cle nchart-ha.",
    ],
    "offline": [
        "ESP32 hors ligne ou mesures périmées : aucune mesure récente fiable disponible. Aucun arrosage ne peut être autorisé sur cette base.",
        "ESP32 offline or readings stale: no reliable recent measurement is available. Watering cannot be authorized on this basis.",
        "لوحة ESP32 غير متصلة أو القياسات قديمة؛ لا تتوفر قراءة حديثة موثوقة ولا يمكن السماح بالري بناءً عليها.",
        "الـESP32 موش متّصلة وإلا القياسات قديمة. ما فماش قياس جديد نجم نعتمد عليه، وما نجمش نسمح بالسقي على هالأساس.",
        "El ESP32 mouch connectee walla les mesures 9dom. Ma fammech mesure jdida fiable, donc ma najjemch nesma7 bel sa9i.",
    ],
    "simulation": [
        "Mesures simulées : ",
        "Simulated readings: ",
        "قياسات محاكاة: ",
        "قياسات من المحاكاة: ",
        "Mesures mel simulation: ",
    ],
    "temperature": [
        "Température de l’air : {temperature:.1f} °C. Humidité de l’air : {humidity:.0f} %.",
        "Air temperature: {temperature:.1f} °C. Air humidity: {humidity:.0f}%.",
        "درجة حرارة الهواء: {temperature:.1f} °م. رطوبة الهواء: {humidity:.0f}٪.",
        "حرارة الجوّ: {temperature:.1f} °C. رطوبة الجوّ: {humidity:.0f}٪.",
        "Skhounet el jaw: {temperature:.1f} °C. Rtoubet el jaw: {humidity:.0f}%.",
    ],
    "zone": [
        "Zone {zone} : {moisture:.0f} % d’indice d’humidité du substrat ({condition})",
        "Zone {zone}: soil moisture index {moisture:.0f}% ({condition})",
        "المنطقة {zone}: مؤشر رطوبة التربة {moisture:.0f}٪ ({condition})",
        "الزون {zone}: مؤشّر رطوبة التراب {moisture:.0f}٪ ({condition})",
        "Zone {zone}: indice rtoubet ettorba {moisture:.0f}% ({condition})",
    ],
    "dry": ["sec", "dry", "جافة", "التراب ناشف", "ettorba nechfa"],
    "wet": [
        "suffisamment humide",
        "sufficiently moist",
        "رطبة بما يكفي",
        "رطوبتو كافية",
        "rtoubtha kefya",
    ],
    "invalid_zone": [
        "Zone {zone} : sonde invalide, aucune valeur exploitable.",
        "Zone {zone}: invalid sensor; no usable reading.",
        "المنطقة {zone}: الحساس غير صالح؛ لا توجد قراءة قابلة للاستخدام.",
        "الزون {zone}: السوندة موش صالحة، ما نجمش نعطيك قياس نعتمد عليه.",
        "Zone {zone}: el sonde invalide, ma fammech mesure fiable.",
    ],
    "calibration": [
        "Ces indices sont relatifs et nécessitent une calibration ; ils ne sont pas une teneur volumique en eau.",
        "These are relative indices requiring calibration, not volumetric water content.",
        "هذه مؤشرات نسبية تتطلب المعايرة، وليست نسبة حجمية للماء في التربة.",
        "هاذم مؤشّرات نسبية يلزمهم معايرة، موش نسبة حجم الماء الحقيقية في التراب.",
        "Hedhom indices relatifs yelzemhom calibration, mouch pourcentage 7a9i9i mta3 volume el me fel torba.",
    ],
    "skipped": [
        "Zone {zone} suffisamment humide : {moisture:.0f} % ≥ seuil {threshold:g} %. Aucun arrosage lancé.",
        "Zone {zone} is sufficiently moist: {moisture:.0f}% ≥ threshold {threshold:g}%. No watering was started.",
        "المنطقة {zone} رطبة بما يكفي: {moisture:.0f}٪ ≥ العتبة {threshold:g}٪. لم يبدأ أي ري.",
        "الزون {zone} رطوبتها كافية: {moisture:.0f}٪ ≥ العتبة {threshold:g}٪. ما شغّلتش السقي.",
        "Zone {zone} rtoubtha kefya: {moisture:.0f}% >= seuil {threshold:g}%. Ma bditch el sa9i.",
    ],
    "water_sim": [
        "Simulation lancée : zone {zone}, {duration:g} s. Orientation de la buse avant activation simulée de la pompe. Aucune pompe réelle n’est actionnée.",
        "Simulation started: zone {zone}, {duration:g} s. The nozzle is positioned before simulated pump activation. No physical pump is operated.",
        "بدأت المحاكاة: المنطقة {zone} لمدة {duration:g} ثوان. تُوجّه الفوهة قبل محاكاة تشغيل المضخة. لا تُشغّل أي مضخة حقيقية.",
        "بدات المحاكاة: الزون {zone}، مدّة {duration:g} ثواني. التيّو يتوجّه قبل تشغيل البومبة في المحاكاة. ما فما حتى بومبة حقيقية تخدم.",
        "El simulation bdet: zone {zone}, {duration:g} s. Ettuyau yetwajjah 9bal el pompe simulee. Ma fammech pompe 7a9i9iya tekhdem.",
    ],
    "water_sent": [
        "Commande envoyée à l’ESP32 : zone {zone}, {duration:g} s. Confirmation matérielle en attente ; je ne confirme pas encore l’exécution ni un volume d’eau.",
        "Command sent to the ESP32: zone {zone}, {duration:g} s. Device confirmation is pending; execution and water volume are not yet confirmed.",
        "أُرسل الأمر إلى ESP32: المنطقة {zone} لمدة {duration:g} ثوان. ننتظر تأكيد اللوحة؛ لم يُؤكد التنفيذ أو حجم الماء.",
        "بعثت الأمر للـESP32: الزون {zone}، مدّة {duration:g} ثواني. نستناو تأكيد الكارت؛ ما نأكّدش توّا التنفيذ وإلا كمّية الماء.",
        "El commande tba3thet lel ESP32: zone {zone}, {duration:g} s. Nestannaw confirmation mel carte; ma n2akkedch taw el execution walla volume el me.",
    ],
    "water_dryrun": [
        "Commande d’essai à sec envoyée : zone {zone}, {duration:g} s. La sortie de pompe est désactivée par le firmware ; aucun arrosage réel n’est confirmé.",
        "Dry-run command sent: zone {zone}, {duration:g} s. The firmware disables the pump output; no real watering is confirmed.",
        "أُرسل أمر اختبار جاف: المنطقة {zone} لمدة {duration:g} ثوان. يعطّل البرنامج خرج المضخة؛ لا يوجد ري حقيقي مؤكد.",
        "بعثت أمر تجربة من غير ماء: الزون {zone}، {duration:g} ثواني. الفيرموار مطفّي خرج البومبة؛ ما فماش سقي حقيقي مؤكّد.",
        "Commande essai a sec tba3thet: zone {zone}, {duration:g} s. El firmware ysakker sortie el pompe; ma fammech sa9i 7a9i9i confirme.",
    ],
    "orient_sim": [
        "Orientation simulée vers la zone {zone}, sans activer la pompe.",
        "Nozzle positioning simulated toward zone {zone}, without activating the pump.",
        "تمت محاكاة توجيه الفوهة نحو المنطقة {zone} دون تشغيل المضخة.",
        "وجّهت التيّو في المحاكاة للزون {zone}، من غير ما نشغّل البومبة.",
        "Wajjaht ettuyau fel simulation lel zone {zone}, men ghir ma nchaghel el pompe.",
    ],
    "orient_sent": [
        "Commande d’orientation envoyée vers la zone {zone}, pompe arrêtée. Le positionnement physique n’est pas encore vérifié.",
        "Positioning command sent for zone {zone}, with the pump off. Physical nozzle position has not been verified.",
        "أُرسل أمر توجيه نحو المنطقة {zone} والمضخة متوقفة. لم يُتحقق من الوضع الفعلي للفوهة.",
        "بعثت أمر توجيه للزون {zone} والبومبة مطفّية. موضع التيّو الحقيقي مازال موش متثبّت منّو.",
        "Ba3atht commande orientation lel zone {zone}, el pompe OFF. Position 7a9i9iya mta3 ettuyau mazelt ma tverifetch.",
    ],
    "stop": [
        "Arrêt demandé et verrou logiciel activé. En matériel, attendre la confirmation de l’ESP32 et utiliser la coupure physique si nécessaire.",
        "Stop requested and software lock enabled. With real hardware, wait for ESP32 confirmation and use the physical cutoff if needed.",
        "طُلب الإيقاف وفُعّل القفل البرمجي. مع المعدات الحقيقية انتظر تأكيد ESP32 واستخدم قاطع الطاقة عند الحاجة.",
        "طلبت التوقيف وفعّلت القفل البرمجي. مع الماتريال الحقيقي استنّى تأكيد الـESP32 واستعمل القاطع اليدوي كان يلزم.",
        "Talabt el stop w fa3alt verrou logiciel. Fel materiel el 7a9i9i estanna confirmation ESP32 w esta3mel coupure physique ken yelzem.",
    ],
    "refused": [
        "Commande non exécutée : {reason}",
        "Command not executed: {reason}",
        "لم يُنفّذ الأمر: {reason}",
        "الأمر ما تنفّذش: {reason}",
        "El commande ma tsaretch: {reason}",
    ],
    "error_generic": [
        "Les conditions de sécurité ne permettent pas cette action. Vérifie la station ; aucune réussite n’est annoncée.",
        "Safety conditions do not permit this action. Check the station; no success is claimed.",
        "شروط السلامة لا تسمح بهذا الإجراء. تحقّق من المحطة؛ لا نؤكد نجاح التنفيذ.",
        "شروط السلامة ما تسمحش بالإجراء هذا. ثبّت في المحطّة؛ ما نعلنش نجاح موش مؤكّد.",
        "Chourout el securite ma tesma7ch bel action hedhi. Thabet fel station; ma n9oulch action nej7et men ghir confirmation.",
    ],
    "error_duration": [
        "La durée autorisée est de 1 à 10 secondes.",
        "The allowed duration is 1–10 seconds.",
        "المدة المسموح بها من ثانية إلى 10 ثوان.",
        "المدّة المسموح بيها من ثانية لـ10 ثواني.",
        "El modda el masmou7 biha men 1 l 10 secondes.",
    ],
    "error_lock": [
        "Arrêt de sécurité actif. Réarme le système après vérification.",
        "Safety stop active. Check the system before rearming it.",
        "إيقاف السلامة فعّال. افحص النظام قبل إعادة تفعيله.",
        "توقيف السلامة مفعّل. ثبّت في السيستام قبل ما تعاود تفعّلو.",
        "Arret securite actif. Thabet fel systeme 9bal rearmement.",
    ],
    "error_tank": [
        "Réservoir insuffisant ou niveau non confirmé.",
        "Insufficient water or tank level not confirmed.",
        "ماء الخزان غير كافٍ أو مستواه غير مؤكد.",
        "الماء في الخزّان موش كافي وإلا المستوى موش مؤكّد.",
        "El me fel reservoir mouch kefi walla niveau mouch confirme.",
    ],
    "error_sensor": [
        "Sonde de cette zone invalide ; arrosage interdit.",
        "This zone’s sensor is invalid; watering is blocked.",
        "حساس هذه المنطقة غير صالح؛ الري ممنوع.",
        "السوندة متاع الزون هاذي موش صالحة؛ السقي ممنوع.",
        "El sonde mta3 el zone hedhi invalide; el sa9i mamnou3.",
    ],
    "error_busy": [
        "Un arrosage est déjà en cours. Attends ou demande son arrêt.",
        "Watering is already running. Wait or request a stop.",
        "الري جارٍ بالفعل. انتظر أو اطلب إيقافه.",
        "فمّا سقي يخدم توّا. استنّى وإلا اطلب توقيفو.",
        "Famma sa9i en cours. Estanna walla otlob stop.",
    ],
    "error_cooldown": [
        "Infiltration en cours : attends encore {seconds} s pour cette zone.",
        "Water is infiltrating: wait another {seconds} s for this zone.",
        "الماء يتسرّب في التربة؛ انتظر {seconds} ثانية إضافية لهذه المنطقة.",
        "الماء مازال يتشرّب في التراب؛ استنّى {seconds} ثانية أخرى للزون هاذي.",
        "El me mazel yetcharreb fel torba; estanna {seconds} s okhrin lel zone hedhi.",
    ],
    "error_budget": [
        "Budget de sécurité de la session atteint. Vérifie l’installation avant une nouvelle session.",
        "Session safety budget reached. Check the installation before a new session.",
        "بُلغ حد السلامة لهذه الجلسة. افحص التركيب قبل بدء جلسة جديدة.",
        "وصلنا لحدّ السلامة متاع السيونس. ثبّت في التركيب قبل سيونس جديدة.",
        "Wsalna lel limite securite mta3 el session. Thabet fel installation 9bal session jdida.",
    ],
    "error_zone": [
        "Zone inconnue : seules les zones 1 et 2 existent.",
        "Unknown zone: only zones 1 and 2 exist.",
        "منطقة غير معروفة؛ توجد المنطقتان 1 و2 فقط.",
        "زون موش معروفة؛ عنا كان الزون 1 والزون 2.",
        "Zone mouch ma3roufa; 3anna ken zone 1 w zone 2.",
    ],
}


# Conversational Tunisian/Arabizi style. Numbers remain factual substitutions.
TEXT['temperature'][4]='S5anet el jaw {temperature:.1f} °C, w rtoubet el jaw {humidity:.0f}%.'
TEXT['zone'][4]='El zone {zone}: rtoubet ettorba {moisture:.0f}% ({condition})'
TEXT['dry'][4]='ettorba nechfa'
TEXT['wet'][4]='mratba behi'
TEXT['calibration'][4]='El pourcentage hedha indice relatif lel rtouba; yelzmou calibration, mouch volume el me fel torba.'
TEXT['water_sim'][4]='Bdit el simulation: bech nwajjah ettuyau lel zone {zone}, ba3d el pompe tekhdem {duration:g} s fel simulation bark. Ma chaghalt 7atta pompe 7a9i9iya.'
TEXT['orient_sim'][4]='Wajjaht ettuyau lel zone {zone} fel simulation, men ghir ma nchaghel el pompe.'
TEXT['skipped'][4]='El zone {zone} mratba behi taw: {moisture:.0f}% (seuil {threshold:g}%). Donc ma bditch el sa9i.'
TEXT['greeting']=['Bonjour ! ','Hello! ','مرحبًا! ','عسلامة! ','3aslema! ']
TEXT['recommend_dry']=[
'Zone {zone} à arroser selon le seuil configuré : humidité {moisture:.0f} %, inférieure à {threshold:g} %. ',
'Zone {zone} needs watering under the configured rule: moisture {moisture:.0f}%, below {threshold:g}%. ',
'المنطقة {zone} تحتاج الري وفق العتبة المضبوطة: رطوبتها {moisture:.0f}٪، أقل من {threshold:g}٪. ',
'الزون {zone} تستحقّ السقي حسب العتبة المضبوطة: رطوبتها {moisture:.0f}٪، أقلّ من {threshold:g}٪. ',
'El zone {zone} test7a9 sa9i taw 7asb el seuil elli 7attineh: rtoubet ettorba {moisture:.0f}%, a9al men {threshold:g}%. '
]
TEXT['recommend_wet']=[
'Zone {zone} suffisamment humide ({moisture:.0f} %) : pas d’arrosage recommandé maintenant. ',
'Zone {zone} is sufficiently moist ({moisture:.0f}%): watering is not recommended now. ',
'المنطقة {zone} رطبة بما يكفي ({moisture:.0f}٪)؛ لا يُنصح بريها الآن. ',
'الزون {zone} رطوبتها كافية ({moisture:.0f}٪)، ما تستحقّش السقي توّا. ',
'El zone {zone} mratba behi ({moisture:.0f}%); ma test7a9ech sa9i taw. '
]
TEXT['recommend_end']=[
'Aucune pompe démarrée. Cette recommandation repose sur les sondes de sol, pas sur la température seule.',
'No pump was started. This recommendation uses soil sensors, not temperature alone.',
'لم تُشغّل أي مضخة. التوصية مبنية على حساسات التربة، وليس على درجة الحرارة وحدها.',
'ما شغّلت حتى بومبة. نعتمد على سوندات التراب، موش على السخانة وحدها.',
'Ma chaghalt 7atta pompe. El conseil hedha mel sondes mta3 ettorba, mouch mel s5ana wa7adha.'
]
TEXT['voice_confirm']=[
'J’ai compris : {action}, zone {zone}{duration}. Confirme avec le bouton ci-dessous avant exécution ; aucune action physique lancée.',
'I understood: {action}, zone {zone}{duration}. Confirm below before execution; no physical action has started.',
'فهمت: {action}، المنطقة {zone}{duration}. أكّد بالزر قبل التنفيذ؛ لم يبدأ أي إجراء فعلي.',
'فهمت: {action}، الزون {zone}{duration}. ثبّت بالزرّ قبل التنفيذ؛ ما بدات حتى حركة حقيقية.',
'Fhemt: {action}, zone {zone}{duration}. Confirmi bel bouton 9bal ma nabda; ma tsaret 7atta action taw.'
]
TEXT['action_water']=['arrosage','watering','ري','سقي','sa9i']
TEXT['action_orient']=['orientation seule','nozzle positioning only','توجيه فقط','توجيه التيّو برك','twajih ettuyau bark']

TEXT['gate_negation']=[
'Compris : aucun arrosage lancé. Si tu veux interrompre un arrosage en cours, dis « stop ».',
'Understood: no watering started. To interrupt watering already in progress, say “stop”.',
'فهمت النفي؛ لم أبدأ الري. لإيقاف ري جارٍ، قل «توقف».',
'فهمتك، ما بديت حتى سقي. كان تحب توقف السقي الي يخدم توة، قول «وقّف».',
'Fhemtek, ma bditch 7atta sa9i. Ken t7eb twa9ef sa9i yekhdem taw, 9olli «stop».'
]
TEXT['gate_question-not-command']=[
'Tu poses une question, donc je ne démarre pas la pompe. Demande quelle zone a besoin d’eau pour consulter les sondes, ou indique un ordre explicite avec la zone et la durée.',
'You asked a question, so I have not started the pump. Ask which zone needs water for sensor-based advice, or give an explicit command with zone and duration.',
'هذا سؤال وليس أمرًا؛ لم أشغّل المضخة. اسأل عن المنطقة المحتاجة للماء أو حدّد أمرًا صريحًا بالمنطقة والمدة.',
'هذا سؤال موش أمر، ما شغّلتش البومبة. اسألني شنية الزون الي تستحق السقي، ولا حدّد الزون وقداش من ثانية باش نسقي.',
'Hedha sou2el mouch ordre, ma chaghaltech el pompe. Es2elni anahi zone test7a9 sa9i, walla 9olli el zone w 9adech men seconde bech nes9i.'
]
TEXT['gate_unsupported-schedule']=[
'La programmation différée n’est pas disponible. Rien n’a été programmé et aucun arrosage lancé.',
'Scheduled watering is not available. Nothing was scheduled and no watering started.',
'الري المؤجل غير متاح؛ لم أبرمج أو أبدأ أي ري.',
'السقي المبرمج لوقت آخر موش متوفر. ما برمجت وما بديت حتى سقي.',
'El programmation l wa9t e5er mouch disponible. Ma programmeet chay w ma bditch sa9i.'
]
TEXT['gate_self-correction']=[
'J’ai repéré une correction : aucune action lancée. Réécris la zone finale et la durée souhaitée.',
'I noticed a correction: no action started. Please give the final zone and duration.',
'لاحظت تصحيحًا؛ لم أنفذ شيئًا. حدّد المنطقة النهائية والمدة.',
'فمّا تصليح في كلامك، ما عملت حتى حركة. ثبّتلي الزون والمدة الي تقصدهم.',
'Famma correction fi klemek, ma 3malt 7atta action. Thabbetli el zone w el duree elli to9sodhom.'
]
TEXT['help'][4]='3aslema! Najjem n9ollek 9adech s5anet el jaw, nwarik rtoubet ettorba w anahi zone test7a9 sa9i. Najjem zeda nwajjah ettuyau, nes9i zone 1 walla 2 men 1 l 10 secondes, w nwa9ef el pompe. Ektebli kima ta7ki, walla esta3mel el micro. Ken 7aja mouch wadha7a, nes2lek 9bal ma na3mel action.'
TEXT['clarify'][4]='N7eb net2akked bech ma na3melch action bel ghalet. T7eb ta3ref les mesures, ta5ou conseil 3al sa9i, walla nes9i? Ken sa9i, 9olli zone 1 walla 2 w 9adech men seconde (1–10). Ma bditch sa9i.'
TEXT['simulation'][4]='Fel simulation: '

def tr(key, locale, **facts):
    return TEXT[key][LOCALES.index(locale if locale in LOCALES else "fr")].format(
        **facts
    )


def error_reply(reason, locale):
    # Classification is only over trusted controller errors, never model content.
    key = "error_generic"
    params = {}
    if "durée" in reason:
        key = "error_duration"
    elif "Zone inconnue" in reason:
        key = "error_zone"
    elif "hors ligne" in reason or "télémétrie" in reason:
        key = "offline"
    elif "réservoir" in reason:
        key = "error_tank"
    elif "Sonde" in reason:
        key = "error_sensor"
    elif "Infiltration" in reason:
        key = "error_cooldown"
        m = re.search(r"(\d+) s", reason)
        params = {"seconds": int(m.group(1)) if m else 15}
    elif "Budget" in reason:
        key = "error_budget"
    elif "déjà en cours" in reason or "Arrête l’arrosage" in reason:
        key = "error_busy"
    elif "sécurité actif" in reason or "verrouillée" in reason:
        key = "error_lock"
    return tr("refused", locale, reason=tr(key, locale, **params))


def readings(ctrl, locale, zone=None, temperature=False):
    if not ctrl.online():
        return tr("offline", locale)
    prefix = tr("simulation", locale) if ctrl.mode == "simulation" else ""
    if temperature:
        return prefix + tr(
            "temperature", locale, temperature=ctrl.temperature, humidity=ctrl.humidity
        )
    zs = [zone] if zone in (1, 2) else [1, 2]
    parts = []
    for i in zs:
        z = ctrl.zones[i]
        parts.append(
            tr(
                "zone",
                locale,
                zone=i,
                moisture=z["moisture"],
                condition=tr(
                    "dry" if z["moisture"] < ctrl.limits.threshold else "wet", locale
                ),
            )
            if z["valid"]
            else tr("invalid_zone", locale, zone=i)
        )
    return prefix + " · ".join(parts) + ". " + tr("calibration", locale)


def recommendation(ctrl,locale,include_temperature=False,greet=False):
    if not ctrl.online():return tr('offline',locale),{}
    pieces=[]
    if include_temperature:pieces.append(readings(ctrl,locale,temperature=True))
    elif ctrl.mode=='simulation':pieces.append(tr('simulation',locale).strip())
    dry=[]
    for i,z in ctrl.zones.items():
        if not z['valid']:pieces.append(tr('invalid_zone',locale,zone=i));continue
        is_dry=z['moisture']<ctrl.limits.threshold
        if is_dry:dry.append(i)
        pieces.append(tr('recommend_dry' if is_dry else 'recommend_wet',locale,zone=i,moisture=z['moisture'],threshold=ctrl.limits.threshold).strip())
    pieces.append(tr('recommend_end',locale))
    if not ctrl.tank_ok:pieces.append(tr('error_tank',locale))
    if ctrl.emergency:pieces.append(tr('error_lock',locale))
    prefix=tr('greeting',locale) if greet else ''
    facts={'observed_at':ctrl.last_seen,'threshold':ctrl.limits.threshold,'dry_zones':dry,'zones':[{'zone':i,'moisture':z['moisture'] if z['valid'] else None,'valid':z['valid']} for i,z in ctrl.zones.items()]}
    if include_temperature:facts.update(temperature=ctrl.temperature,humidity=ctrl.humidity)
    return prefix+'\n'.join(pieces),facts
