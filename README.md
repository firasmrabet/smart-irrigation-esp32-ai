> **Aperçu simplifié actuel :** lancer `python backend/preview.py`, ouvrir Configuration, saisir directement une clé Groq et cliquer « Tester et activer le LLM réel ». Aucune clé opérateur manuelle n’est demandée en simulation. La clé Groq est isolée par session de navigateur et conservée en mémoire seulement. Le mode matériel conserve son authentification. Les anciennes instructions de formulaire protégé par clé opérateur ci-dessous concernent uniquement le lancement classique, pas cet aperçu simplifié.

# Smart Irrigation — Une irrigation qui vous écoute 🌱

Application fullstack pour une maquette à **deux zones**, une buse orientée par **un servo**, une pompe, deux sondes de sol et un DHT22. Développée pour le projet semestriel ENISo de Firas Mrabet.

## Ce qui fonctionne dans cette livraison

- Interface React + TypeScript responsive, sans CDN ni police distante.
- Tableau de bord, courbes, deux zones, commandes avec confirmation, chat, journal et export CSV.
- API Python/FastAPI, SQLite, validation Pydantic, contrôle déterministe des actions.
- Simulation explicite : sol qui sèche, impulsions d'arrosage, temps d'infiltration, défaut sonde et réservoir vide.
- Chat français / tunisien / Arabizi pour les intentions testées. **Sans clé API : moteur à règles, pas un LLM universel.**
- Connecteur LLM compatible OpenAI optionnel : extraction JSON, schéma strict et repli local. Clé côté serveur uniquement.
- Contrat HTTP ESP32, authentification opérateur/appareil distincte, confirmation matérielle.
- Firmware C++ PlatformIO compilé pour ESP32-WROOM-32. **Compilation validée ; aucun essai physique réalisé.**

**L'aperçu tourne par défaut en SIMULATION. Aucune pompe réelle n'y est connectée.**

## Démarrage local (Linux / macOS)

Prérequis : Python 3.11–3.13, Node.js 20+, npm.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd frontend
npm ci
npm run build
cd ..
cp .env.example .env
./run.sh
```

Ouvrir **http://localhost:8000**. Documentation API : **http://localhost:8000/docs**.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
cd frontend
npm ci
npm run build
cd ..
Copy-Item .env.example .env
.\run.ps1
```

Si les scripts PowerShell sont bloqués, utiliser des variables d'environnement définies manuellement puis `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000`.

### Développement avec rechargement

Terminal 1 : `python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000`.
Terminal 2, dans `frontend` : `npm run dev`. Ouvrir l'URL Vite indiquée (généralement port 5173). Le proxy relaie `/api` au serveur.

### Docker (configuration fournie, non exécutée dans le sandbox)

`docker compose up --build`. Volume SQLite persistant. Ne pas exposer le mode matériel sur Internet.

## Démonstration en 2 minutes

1. Laboratoire → **Un sol qui a soif**.
2. Chat : `Quel est l'état des deux zones ?` puis `قداش الحرارة؟`.
3. Chat : `Arrose la zone 1 pendant 3 secondes si elle est sèche`.
4. Observer orientation simulée, phase d'arrosage et évolution de la zone 1.
5. Chat : `Arrose la zone 2 si elle est sèche` → aucun déclenchement car le sol est déjà humide.
6. Laboratoire → **Réservoir vide** → demande d'arrosage refusée.
7. Arrêt de sécurité → verrou logiciel ; rétablir le réservoir puis réarmer.
8. Journal → export CSV.

Les scénarios ne réinitialisent pas le budget de 60 s ni le temps d'infiltration de 15 s. C'est volontaire. Pour une nouvelle session, redémarrer le serveur ; en matériel, le budget local du firmware nécessite aussi un redémarrage contrôlé de la carte. Ne pas utiliser les redémarrages pour contourner les limites d'une vraie installation.

## Activer un LLM (optionnel)

Dans `.env` :

```ini
CHAT_PROVIDER=openai-compatible
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=votre_cle
```

Adapter l'URL et le modèle au fournisseur compatible choisi (par exemple Groq ou un serveur local compatible). Aucune API payante n'est nécessaire pour la simulation. Disponibilité, coût et qualité tunisienne dépendent du modèle. Les appels externes réels ne sont pas validés sans clé : les tests utilisent des réponses simulées. L'API reçoit le texte et la zone de contexte, pas les mesures. Le serveur produit les réponses de mesure et d'exécution à partir de son état réel. Timeout de 8 s, repli sur règles en cas d'échec.

## Intégrer l'ESP32

- **Arduino IDE (recommandé — matériel réel)** :
  1. Installer la carte **esp32** (Espressif Systems) dans *Gestionnaire de cartes*, puis sélectionner **ESP32 Dev Module**.
  2. Installer ces 3 bibliothèques dans *Gestionnaire de bibliothèques* :
     - **`ArduinoJson`** (Benoit Blanchon)
     - **`ESP32Servo`** (Kevin Harrington)
     - **`DHT sensor library for ESPx`** (beegee_tokyo)
  3. Ouvrir `firmware_arduino/Smart_Irrigation_ESP32/Smart_Irrigation_ESP32.ino`.
  4. Copier `config.example.h` → `config.h` et remplir :
     - `WIFI_SSID` et `WIFI_PASSWORD` (Wi-Fi **2.4 GHz** uniquement)
     - `SERVER_URL` : IP locale du PC (`ipconfig` sur Windows, ex. `"http://192.168.1.22:8000"`, jamais `localhost`)
     - `DEVICE_TOKEN` : même jeton (≥ 16 caractères) que dans `.env`
     - `DRY_RUN false` pour activer la pompe réelle (`true` pour test à sec) et `PUMP_ACTIVE_HIGH` selon le relais (`true` pour actif HIGH, `false` pour actif LOW).
  5. Dans `.env` (copié depuis `.env.example`), mettre `DEVICE_MODE=hardware`, `OPERATOR_TOKEN=<16+ car.>` et `DEVICE_TOKEN=<16+ car.>`.
  6. Autoriser le port TCP **8000** dans le pare-feu Windows (réseau privé) pour que l'ESP32 puisse envoyer sa télémétrie au PC.
- **PlatformIO** : voir **[docs/INTEGRATION_ESP32.md](docs/INTEGRATION_ESP32.md)**. Il faut seulement adapter les secrets, l'adresse IP locale, les angles et la calibration, puis suivre la procédure progressive. Ce n'est pas « brancher et démarrer la pompe » : validation du montage et essais à sec obligatoires.

**HTTP sur Wi-Fi local**, pas MQTT dans cette livraison. Un seul processus serveur (`--workers 1`) et un seul ESP32 sont supportés ; l'état actif du contrôleur est en mémoire. La commande d’orientation seule est disponible depuis le panneau manuel et le chat (« Oriente la buse vers la zone 2 »), sans activation de la pompe.

Le journal et les échantillons sont persistants en SQLite. L'historique du chat affiché est propre à l'onglet et repart à l'accueil au rechargement ; les échanges restent journalisés côté serveur. Cette version est un prototype pédagogique monoposte, pas un service multi-utilisateur de production.

## Tests reproductibles

```bash
python -m pytest -q
cd frontend && npm run build && cd ..
pip install playwright
python -m playwright install chromium
# Linux au besoin : python -m playwright install-deps chromium
# Démarrer le serveur EN SIMULATION dans un autre terminal, puis :
python tests/browser_check.py
pip install platformio
cp firmware/include/config.example.h firmware/include/config.h
pio run -d firmware
```

Les tests navigateur modifient la simulation. Ne jamais les exécuter contre un prototype réel. Résultats de cette exécution : **[docs/RAPPORT_TESTS.md](docs/RAPPORT_TESTS.md)**.

## Arborescence

```text
backend/           API, contrôleur, interpréteur et connecteur LLM
frontend/          React, TypeScript, styles et illustrations SVG locales
firmware/          source ESP32 et configuration de référence
 tests/            tests unitaires, API, contrat matériel et navigateur
 docs/             intégration, architecture et résultats
 artifacts/        captures et logs de validation
```

## Limites et sécurité

- Pas de certification de sécurité, de mesure de volume sans débitmètre ou de diagnostic agronomique.
- Un pourcentage est un indice de substrat calibré, pas un taux d'eau absolu.
- Un état `completed` confirme une séquence du firmware, pas l'écoulement effectif de l'eau.
- Un arrêt réseau n'est pas instantané ni équivalent à une coupure physique.
- Sans flotteur, le réservoir est confirmé manuellement, pas mesuré.
- Les valeurs d'angles / sondes sont des exemples à calibrer.
- Le choix du câblage, de la pompe, du MOSFET et des alimentations doit être validé sur les références réelles.
- Utiliser uniquement un réseau privé fiable. HTTP transporte les jetons en clair : TLS/reverse proxy, gestion de comptes, audit sécurité et persistance renforcée sont requis avant une exposition distante réelle.

## Configuration Groq depuis le navigateur (ajout)

Pour éviter de transmettre une clé dans le chat :

1. Définir une `OPERATOR_TOKEN` forte côté serveur, puis démarrer l'application.
2. Dans **Configuration**, enregistrer cette clé opérateur pour l'onglet.
3. Dans **Connecter le vrai LLM · Groq**, choisir un modèle et saisir une nouvelle clé dédiée.
4. Cliquer **Tester et activer le LLM réel**. Le serveur effectue un vrai appel HTTPS à Groq, valide le JSON et n'active la configuration qu'en cas de succès.
5. Les réponses du chat sont marquées **Groq · LLM réel**, **Repli local** ou **Local** selon le moteur effectivement utilisé.

La clé Groq saisie n'est pas enregistrée dans sessionStorage, SQLite, le code ou les logs applicatifs. Elle reste en mémoire du serveur et est perdue au redémarrage. Le champ est vidé après chaque tentative. **Déconnecter Groq** retire la configuration en mémoire mais ne révoque pas la clé chez le fournisseur. Ne pas ajouter de journalisation des corps de requêtes dans un proxy.

L'endpoint de configuration refuse de fonctionner sans protection opérateur. Utiliser l'aperçu HTTPS de la plateforme ou un réseau local maîtrisé ; ne pas partager le jeton opérateur. `python backend/preview.py` lance une simulation protégée et crée un fichier d'accès personnel à côté du dossier projet. Ce fichier ne contient pas de clé Groq et ne doit pas être partagé ni ajouté à l'archive.

Une clé publiée dans une capture ou une conversation doit être révoquée, même si elle est gratuite.

## Réponses dans la langue du message

Le chat sélectionne la langue **à chaque tour** : français (`fr`), anglais (`en`), arabe standard (`ar`), tunisien (`ar-TN`) et Arabizi (`aeb-Latn`). Un message clairement anglais remplace immédiatement la langue précédente. Une entrée sans indice linguistique (« OK », « zone 1 ») conserve le contexte transmis par le navigateur.

Le modèle extrait uniquement une intention structurée. Les mesures, refus, confirmations et clarifications sont rendus depuis des **modèles de réponse relus**, sans traduction générative de chiffres. L'API expose `language`, `reply_source`, `facts` et `fallback_reason`. Les mesures simulées sont explicitement désignées ; les sondes invalides et données périmées ne produisent pas de chiffres utilisables. Une réponse libre du modèle prétendant une température ou une réussite est ignorée. Toute action non explicitement reconnue demande clarification ; une contradiction de cible déclenche le repli sûr.

Le repli local indique sa cause sans données sensibles. L'attente du fournisseur est de 25 s (connexion 5 s), avec raisonnement réduit pour GPT-OSS chez Groq. Cela ne garantit ni l'absence de quotas ni une compréhension linguistique universelle. Les appels LLM réels restent à vérifier avec la clé de la session après chaque redémarrage.

### Conversation tounsi et entrée vocale
- Arabizi naturel, avec conservation des chiffres et faits mesurés. Exemple : `3aslema n7eb n9is s5ana w 9oli chkounha zone eli lezm ns9iouha` donne température **et** conseil par zone, sans lancer l'arrosage.
- Bouton **Parler**, 30 secondes maximum, autorisation micro en HTTPS (ou localhost), choix automatique / Tounsi→Arabizi / تونسي→عربي / français / anglais.
- Consentement avant envoi à **Groq** ; transcription avec `whisper-large-v3`, même clé Groq de session, jamais dans le navigateur. Audio limité à 5 Mo, en mémoire, non enregistré par Smart Irrigation. Le texte peut figurer au journal comme les messages écrits ; les politiques de traitement Groq restent applicables.
- Requêtes de lecture reconnues avec confiance : traitement direct. Texte incertain : édition et envoi manuel. Les seuils de confiance ne garantissent pas l'absence d'erreurs de reconnaissance.
- Arrosage et orientation vocaux : bouton de confirmation obligatoire, jeton de session à usage unique valable 60 s, contrôles de sécurité revérifiés à la confirmation. Arrêt immédiat sans confirmation. Les recommandations ne sont pas une autorisation d'arroser.
- `/api/voice/transcribe?hint=auto|tn|tn-Latn|fr|en` : POST audio binaire ; `/api/voice/confirm` et `/api/voice/cancel` : POST `{ "id": "jeton reçu" }`. Authentification identique aux autres commandes ; aucune authentification opérateur ajoutée en simulation directe.
- Limites : 160 tests backend passants ; navigateur validé avec microphone/transcription **simulés**. Aucun essai de voix réelle ni appel Groq réel effectué ici ; la qualité derja doit être vérifiée avec votre voix et votre configuration. Le système ne prétend pas comprendre toutes les orthographes ou tous les accents.

### Correctif derja et autorisations micro
- Reconnaissance testée de `3slema 9adech s5ana?` et `anahi zone eli test7a9 nes9iouha?`, ainsi que anehi/enahi/tist7a9 et variantes arabes. La seconde est une recommandation, jamais un ordre de pompe.
- GPT-OSS/Groq : schéma JSON strict explicite ; réponses compatibles normalisées uniquement pour les enveloppes Markdown et valeurs par défaut nulles. Aucune réparation permissive des zones ou durées hors limites. Ce correctif est testé sur fixtures, pas sur un compte Groq réel.
- Refus de micro : diagnostic navigateur/permissions système et détection de politique iframe si disponible. Lien « Ouvrir Smart Irrigation dans un nouvel onglet ». Le site ne peut pas contourner les restrictions d'une page parente.
- Solution sans micro navigateur : **Importer un vocal** (WebM/Ogg/WAV/M4A/MP3, 30 s / 5 Mo), avec consentement Groq et mêmes confirmations de sécurité.
- Actualisation des validations : **169 tests backend passants**, build réussi, parcours navigateur supplémentaires « permission denied → lien nouvel onglet → import audio », sur transcription simulée. Pour vérifier votre voix : essai utilisateur avec clé Groq valide et permissions effectives nécessaires.

### Couche derja augmentée — implémentée
Normalisation prudente + 42 exemples originaux + recherche locale par trigrammes + exemples/contextes transmis à l’appel structuré existant. Panneau « Compréhension », suivi de lecture `w thenya?`, réponses distinctes aux négations/questions/programmation différée, protection contre la modification de durée par le modèle. Le vocabulaire vocal est enrichi et la relecture des segments incertains est renforcée.

**205 tests backend PASS**, build PASS, parcours Chromium derja/voix simulée/permissions/alternance de langue PASS. Ceci mesure les cas logiciels, pas la précision générale du LLM ou de Whisper en tunisien. Aucun appel Groq réel ni fine-tuning effectué. Recherche locale gratuite ; texte et voix Groq restent soumis aux quotas/tarifs du compte. Architecture, limites et scénario de démonstration : `docs/DERJA_IMPLEMENTATION.md`.
