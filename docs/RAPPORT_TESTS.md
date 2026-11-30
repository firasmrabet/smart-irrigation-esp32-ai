# Rapport de vérification — Smart Irrigation v1.0

## Résumé

| Vérification exécutée | Résultat |
|---|---|
| Tests Python, contrôleur / API / langues / contrat matériel | **80 réussis** |
| Compilation TypeScript et bundle Vite | **Réussie** |
| Parcours navigateur Chromium, ordinateur et mobile | **Réussi — 18 vérifications** |
| Erreurs JavaScript durant le parcours | **Aucune observée** |
| Débordement horizontal à 390 px | **Aucun observé** |
| Compilation ESP32 PlatformIO / esp32dev | **Réussie** |
| Essais pompe / servo / sondes réels | **Non réalisés — matériel absent** |
| Appels réels à un fournisseur LLM | **Non réalisés — aucune clé fournie** |
| Construction / exécution Docker | **Non exécutée** |

Ce rapport ne signifie pas « absence de tout bug » ou « validation de sécurité ». Il décrit les vérifications effectivement exécutées dans le sandbox.

## Tests Python

Commande : `python -m pytest -q`.

80 cas couvrent :
- reconnaissance du français, du tunisien en arabe et de l'Arabizi ; chiffres arabes ; contexte de zone ;
- statut, température, arrosage et orientation seule ;
- clarification d'une zone manquante, de plusieurs zones ou d'une zone inexistante ;
- absence d'action sur des formulations négatives, exemples et durées ambiguës sélectionnés ;
- durées hors limites, NaN et infini ;
- déclenchement conditionnel uniquement si sec ;
- un seul cycle à la fois, temps d'infiltration et budget ;
- refus pour réservoir vide, sonde invalide, télémétrie périmée ou verrou ;
- arrêt sur défaut pendant une simulation et expiration d'un état matériel ;
- authentification opérateur et appareil ;
- télémétrie matérielle simulée par client HTTP, commande en attente, accusé watering / completed et absence de double comptage ;
- désactivation des scénarios simulés en mode matériel ;
- réponses LLM artificielles invalides, repli local, extraction valide et arrêt local prioritaire.

Un avertissement de dépréciation Starlette/httpx apparaît dans le client de test ; il ne fait échouer aucun test. Les tests de contrat matériel simulent l'ESP32 au niveau HTTP : ils n'exécutent pas son firmware sur une carte.

Journal brut : `artifacts/backend-tests.log`.

## Parcours navigateur

Commande : `python tests/browser_check.py`, contre le serveur démarré en simulation.

18 vérifications : deux zones affichées ; consultation française ; température en tunisien ; orientation sans pompe ; confirmation manuelle ; cycle simulé complet ; journal ; téléchargement CSV ; réservoir vide bloquant ; panneau sécurité ; restauration scénario ; arrêt ; réarmement ; configuration ; rendu desktop ; mobile 390 px sans débordement ; navigation mobile ; aucune erreur JS.

Captures : `artifacts/dashboard-desktop.png`, `dashboard-after-tests.png`, `dashboard-mobile.png`.
Résultat structuré : `artifacts/browser-tests.json`.

## Compilation du firmware

Commande : `pio run -d firmware`.

Cible : ESP32 Dev Module, plateforme espressif32 6.10.0, framework Arduino ESP32 2.0.17.
Bibliothèques : ArduinoJson 7.4.3 ; ESP32Servo 3.2.1 ; DHTesp 1.19.0.
Dernière compilation : environ **47 504 octets RAM (14,5 %)** et **952 865 octets flash (72,7 %)**.

Le build utilise les valeurs d'exemple, **DRY_RUN=true**, calibration non confirmée et réservoir non confirmé. Il ne constitue pas un binaire prêt à arroser. Les identifiants Wi-Fi et le jeton devront être remplacés et le code recompilé localement. Aucun téléversement ni test électrique n'a été fait.

Journal brut : `artifacts/firmware-build.log`.

## À vérifier lors de l'intégration

1. Références électriques réelles, alimentation et état OFF au démarrage.
2. Calibration des deux sondes et fiabilité de leur validation.
3. Angles physiques des deux positions et effort du tuyau sur le servo.
4. Débit, infiltration, fuite et éventuel siphonnage.
5. Coupure physique et comportement de perte Wi-Fi.
6. Durée réelle de commutation et retours matériels.
7. Qualité du tunisien libre avec le fournisseur LLM choisi si activé.

Consulter `docs/INTEGRATION_ESP32.md` avant toute mise en eau.

## Mise à jour — formulaire Groq protégé

La suite Python compte désormais **86 tests réussis**. Six nouveaux tests couvrent l'authentification de configuration, la non-divulgation de la clé dans les réponses et le journal, la suppression en mémoire, les erreurs de validation expurgées, le traitement de quota et le refus de journaliser une clé collée dans le chat. Les réponses Groq sont simulées dans ces tests.

Un parcours Chromium supplémentaire a validé : connexion opérateur, champ Groq masqué, refus d'une clé de format incorrect avant tout appel externe, effacement du champ et absence d'erreurs JavaScript. Résultats : `artifacts/protected-form-tests.json`.

**Aucune clé utilisateur publiée dans la conversation n'a été utilisée. Aucun appel réel à Groq avec une clé valide n'a encore été validé.** Le bouton « Tester et activer » effectue cette vérification à la saisie d'une nouvelle clé par l'utilisateur.


## Mise à jour — accès direct sans clé opérateur en simulation

**92 tests Python réussis.** Nouveaux tests : accès direct au tableau de bord, session navigateur automatique obligatoire pour configurer Groq, isolation de deux clés entre navigateurs, déconnexion d’une session sans effet sur l’autre, rejet des identifiants de session invalides et expiration des clés inactives après deux heures.

Le navigateur Chromium a confirmé l’absence de formulaire opérateur, l’accès aux deux zones, la disponibilité du formulaire Groq, le rejet d’une clé de format invalide et l’absence d’erreurs JS (`artifacts/direct-form-tests.json`). Aucun appel fournisseur valide n’a été exécuté sans nouvelle clé utilisateur.

## Mise à jour — réponses multilingues factuelles

**142 tests Python réussis.** Les 50 nouveaux cas couvrent la détection par message, le changement de langue dans une conversation, les réponses et refus en cinq variantes linguistiques, les faux chiffres et confirmations dans une réponse LLM simulée, une cible modifiée par le modèle, les sondes invalides, les mesures périmées et les diagnostics de repli expurgés.

Le parcours Chromium a également envoyé successivement des demandes de température en français → anglais → tunisien → arabe standard → Arabizi → français. Le texte et la valeur simulée de 24,6 °C ont été vérifiés à chaque tour. Aucune erreur JavaScript observée. Résultat : `artifacts/multilingual-browser-tests.json`. Ces vérifications utilisent le moteur local ou des réponses fournisseur simulées, pas une nouvelle clé Groq réelle.

La compilation React/TypeScript et le parcours fonctionnel antérieur (18 vérifications) ont été réexécutés avec succès. Il ne s'agit pas d'une garantie de compréhension parfaite de toute formulation ni d'une validation matérielle.

## Extension Arabizi / vocal
- 160 tests backend passants (18 nouveaux) : requête composée exacte, conseils sans action, confirmation unique/expiration/annulation, recontrôle réservoir, langue vocale, audio invalide/trop volumineux, silence et transcription incertaine. Un avertissement de dépréciation TestClient, pas un échec.
- Build React/TypeScript réussi.
- `tests/voice_browser_check.py` : PASS, cycle recorder, auto-envoi lecture, confirmation d'action, édition transcription incertaine, changement français, zéro erreur JavaScript. Capture `artifacts/voice-chat.png`.
- Tests STT et recorder sur fixtures : ne constituent pas une mesure de précision Whisper, un essai de microphone physique ou une validation hydraulique.

## Correctif suite au retour utilisateur
169 tests backend passants, dont les deux formulations utilisateur exactes, variantes anahi/anehi/enahi et arabe, JSON avec valeurs nulles / enveloppe Markdown et refus des zones/durées dangereuses.
Build TypeScript/Vite réussi. `tests/mic_permissions_browser_check.py` PASS : demandes exactes, refus navigateur explicite, lien nouvel onglet, import fichier avec transcription mockée ; zéro erreur JavaScript. Le précédent parcours recorder/confirmation reste PASS.
Aucun test de précision derja réelle ni de permission micro sur le navigateur personnel de l’utilisateur. Les restrictions d’iframe nécessitent une permission de la page parente ou l’ouverture directe de l’application.

## Couche derja augmentée v1
205 tests backend PASS (36 nouveaux depuis 169) : aliases conservant les paramètres, négations, questions non impératives, planification non supportée, corrections ambiguës, contexte de lecture, recherche d’exemples, injection des démonstrations dans l’appel fournisseur mocké, contrôle de durée contradictoire. Les exemples et tests sont rédigés pour le projet : pas un benchmark natif indépendant.
Build TypeScript/Vite PASS. `tests/derja_browser_check.py` : huit messages, panneau explicatif, zéro erreur JavaScript ; PASS. Réexécution des parcours vocal mocké, permissions/import mocké, alternance multilingue : PASS. Preuves sous `artifacts/`. Aucun test audio physique ni appel LLM réel effectué.
