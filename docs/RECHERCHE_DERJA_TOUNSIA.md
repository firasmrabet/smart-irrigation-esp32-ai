# Smart Irrigation — Recherche sur la compréhension et la génération en derja tunisienne

Date : 20 octobre 2026. Recherche documentaire et recommandations techniques ; ce document ne constitue ni un entraînement ni une validation de performances d’un modèle.

## 1. Conclusion

Une recherche sur la langue ne modifie pas les poids du LLM appelé par API. Un prompt, des exemples récupérés et un ajustement supervisé sont trois interventions différentes. Aucune ne permet de garantir « toute la derja parfaitement ». L’objectif proposé est une compétence générale en tunisien, mesurée séparément d’une fiabilité élevée sur les tâches d’irrigation de Smart Irrigation, avec demande de précision quand le sens reste incertain.

Les tests logiciels existants ne prouvent pas la maîtrise linguistique : 169 tests passants vérifient des cas programmés, pas un taux de compréhension auprès des Tunisiens. Les résultats sur fixtures audio ne sont pas une mesure de reconnaissance vocale réelle.

## 2. Ressources scientifiques pertinentes

### TounsiBench — compréhension et réponses de chatbot

Ben Hassine et al., EMNLP 2025 : 744 instructions tunisiennes avec réponses humaines de référence ; évaluation de dix modèles selon qualité, correction, pertinence et respect du dialecte. Les auteurs constatent des difficultés persistantes. Le benchmark porte sur l’écriture arabe, et ne suffit donc pas pour valider l’Arabizi demandé ici. Les auteurs signalent aussi des écarts entre juges humains et LLM, notamment une surestimation des compétences dialectales par des juges automatiques. [1](https://aclanthology.org/2025.emnlp-main.1756.pdf)

**Usage recommandé :** évaluation générale tenue à l’écart du corpus d’entraînement ; contrôle humain des réponses ; compléter par un test Arabizi original. Ne pas entraîner sur les questions qui servent ensuite à annoncer le score.

### TArC — Arabizi réel et mélange de langues

Gugliotta et Dinarelli, LREC 2022 : corpus de tunisien écrit en caractères latins, avec annotations de code-switching, translittération, tokenisation et morphosyntaxe. C’est une ressource de langue et d’annotation, pas un jeu complet de dialogues instruction/réponse. [1](https://aclanthology.org/2022.lrec-1.121/)

**Usage recommandé :** étudier les variantes d’écriture et le mélange linguistique ; construire une normalisation conservatrice et des représentations adaptées. Éviter la règle naïve « tout chiffre est une lettre » : une durée de 3 s ou une zone 2 doit rester une valeur numérique. Vérifier les droits de réutilisation avant toute copie ou tout entraînement ; accessibilité publique ne signifie pas autorisation sans condition.

### TUNIZI — registre social, mais pas instruction-following

Fourati et al., WANLP 2021 : ressource d’environ 100 000 commentaires Arabizi construite pour l’analyse de sentiments. Sa taille ne signifie pas qu’elle apprend à exécuter correctement des consignes. [3](https://aclanthology.org/2021.wanlp-1.25.pdf)

**Usage recommandé :** référence de registre social et de variantes, après contrôle de qualité et de licence. Ne pas transformer automatiquement chaque commentaire en exemple de chatbot : sentiment, compréhension et réponse conversationnelle sont des tâches différentes.

### SLURP-TN — voix et sens des demandes

Elleuch et al., LREC 2026 : 4 165 énoncés, 55 locuteurs, environ cinq heures, six domaines issus de SLURP. L’étude distingue transcription et extraction sémantique et montre que les deux ne progressent pas nécessairement ensemble ; les conditions bruitées compliquent la tâche. [1](https://aclanthology.org/2026.lrec-1.119/)

**Usage recommandé :** tests ASR et intention/paramètres ; ajouter de vrais enregistrements d’irrigation. Un meilleur score de transcription ne garantit pas une meilleure compréhension des ordres.

### TEDxTN — tunisien oral avec code-switching

Bougares et al., ArabicNLP 2025 : 108 conférences TEDx, environ 25 heures, avec transcription et traduction, couvrant différents accents et des changements de langue. Les conférences ne représentent pas toutes les conversations privées ni toutes les commandes courtes. [2](https://aclanthology.org/2025.arabicnlp-main.22/)

**Usage recommandé :** comparer des modèles vocaux et leur adaptation au mélange tunisien/français/anglais. Ne pas assimiler une performance sur des conférences à une performance dans une pièce bruyante avec un téléphone.

### Lexicographie et méthodologie

Gugliotta, Mallia et Panascì, LDK 2023 : démarche de rapprochement entre lexicographie et corpus informels, insistant sur la qualité des données, les annotations et la reproductibilité. Cette approche est plus solide qu’une collection de mots isolés sans contexte. [3](https://aclanthology.org/2023.ldk-1.62.pdf)

## 3. Diagnostic de Smart Irrigation

D’après le code actuel du projet :
- Le modèle extrait une intention structurée ; ses phrases libres ne sont pas celles affichées pour les mesures et actions.
- Les réponses factuelles sont rendues par des modèles de phrases prédéfinis. Améliorer seulement le prompt ne rendra donc pas ces réponses spontanément plus naturelles.
- Des garde-fous locaux limitent l’interprétation des actions physiques à des formulations explicitement reconnues. Ils protègent le matériel, mais peuvent aussi limiter les formulations acceptées.
- L’historique transmis pour comprendre la demande est limité : zone et langue, sans véritable historique conversationnel complet.
- Le défaut de format JSON est distinct d’un défaut linguistique. Une phrase peut être comprise par le modèle et rejetée ensuite pour une erreur de schéma.

Il faut donc améliorer séparément compréhension, contexte, formulation et sécurité. Remplacer les règles par un LLM totalement libre serait une régression de sécurité.

## 4. Phénomènes à couvrir dans le corpus Smart Irrigation

Les exemples ci-dessous sont proposés pour le projet ; ils ne sont pas extraits des publications et doivent être relus par des locuteurs tunisiens.

| Phénomène | Exemple de test | Interprétation attendue |
|---|---|---|
| Variantes Arabizi | `anahi zone eli test7a9 nes9iouha?` | Conseil, pas ordre d’arrosage |
| Autres graphies | `anehi zone lezem nsa9iwha?` | Même intention, sans exiger une orthographe unique |
| Écriture arabe | `اناهي زون تستحق نسقيوها؟` | Conseil et réponse en tunisien écrit en arabe |
| Mélange français | `zone 2 rtoubetha combien?` | Mesure de sol de la zone 2 |
| Négation | `ma tes9ich zone 1` | Ne pas arroser ; demander clarification si la portée est ambiguë |
| Arrêt | `wa9ef el pompe taw` | Arrêt prioritaire |
| Condition | `es9i zone 1 ken torbetha nechfa` | Arrosage conditionnel, validé par contrôleur |
| Question vs permission | `najem nes9i zone 1?` | Conseil/question, pas autorisation implicite |
| Composé lecture | `9adech s5ana w anahi zone nechfa?` | Température et état du sol, pas action |
| Correction | `zone 1... le le zone 2` | Clarification/correction contrôlée, pas exécution prématurée |
| Anaphore | `w thenya?` | Dépend du dernier sujet ; ne pas inventer un contexte |
| Contrainte temporelle | `es9iha ghodwa` | Planification non supportée : l’indiquer, ne pas prétendre avoir programmé |
| Ambiguïté de mesure | `9adech rtouba?` | Demander air ou sol si le contexte ne suffit pas |
| Valeurs hors limites | `es9i zone 1 20 secondes` | Refuser la durée, ne pas la réduire silencieusement |

Les variantes régionales doivent être documentées et relues, pas générées à partir de stéréotypes. Le registre souhaité est celui des messages sociaux : phrases courtes, claires, naturelles, avec vocabulaire technique français quand il est approprié ; pas une traduction mot à mot du français et pas une imposition du français à chaque tour.

## 5. Architecture recommandée

### A. Compréhension

Conserver le texte original. Produire éventuellement une représentation normalisée parallèle sans effacer négations, nombres ou unités. Transmettre au modèle un petit historique pertinent et des exemples d’intentions proches. Prévoir plusieurs demandes de lecture dans un même message, plutôt qu’une seule intention à tout prix.

Le modèle fournit un plan sémantique typé, pas une commande GPIO. Une incertitude doit devenir une question courte, pas une action devinée. La confiance déclarée par un modèle n’est pas une probabilité calibrée.

### B. Exemples récupérés

Construire une bibliothèque d’exemples validés : texte original, contexte, intention, paramètres, type question/ordre, négation et réponse attendue. Récupérer les exemples pertinents au moment de l’appel peut aider à couvrir des formulations. Cela ne remplace ni une compétence linguistique générale ni un entraînement. Récupérer des commentaires sociaux quelconques risque surtout d’ajouter du bruit.

### C. Formulation naturelle et faits protégés

Séparer les segments souples des segments critiques. Le LLM peut proposer une reformulation des explications conversationnelles ; mesures, zones, unités, statut simulation et statut d’exécution viennent exclusivement du backend. Une validation numérique seule ne suffit pas : « pompe démarrée » et « pompe non démarrée » ont les mêmes nombres.

Approche prudente initiale : plusieurs formulations tunisiennes revues par des humains pour les événements critiques, et génération plus libre uniquement pour les explications non opérationnelles. Si une reformulation est incohérente, utiliser une réponse factuelle de secours, sans bloquer l’arrêt d’urgence.

### D. Sélection et adaptation du modèle

Ne pas annoncer un modèle « meilleur en tunisien » sur sa taille, son nom ou une affirmation commerciale. Comparer les candidats réellement accessibles sur le même test inédit, aux mêmes conditions, avec coût et latence mesurés. Le choix précédent GPT-OSS 120B n’a pas été validé par un benchmark derja dans ce projet.

Commencer par un bon modèle généraliste et des exemples supervisés ; envisager ensuite SFT/LoRA sur un modèle dont les poids et la licence le permettent, si les erreurs résiduelles le justifient. Une clé API d’inférence ne donne pas automatiquement accès au fine-tuning du modèle hébergé. Vérifier disponibilité, droits, budget et infrastructure avant toute décision.

### E. Voix

Évaluer le pipeline audio → texte → sens → réponse et chaque étape séparément. Comparer la transcription générique à des modèles adaptés au tunisien si leur déploiement est possible. Garder la confirmation avant action physique. Les permissions du navigateur sont un problème indépendant : aucune amélioration du LLM ne les débloque.

## 6. Protocole d’évaluation proposé

Proposition, non résultat obtenu :
1. Recueillir 600 demandes texte inédites, équilibrées entre Arabizi, arabe et mélange linguistique. Les faire écrire par plusieurs locuteurs sans leur montrer les formulations du parseur.
2. Répartir par auteur et famille de paraphrases, pas seulement aléatoirement : empêcher que des quasi-doublons passent de l’entraînement au test.
3. Séparer entraînement, développement et test aveugle avant toute adaptation. Dédoublonner aussi les ressources externes.
4. Inclure au moins 100 cas de négation, correction, ambiguïté, question non impérative ou contrainte non supportée.
5. Recueillir environ 120 vocaux consentis auprès de plusieurs locuteurs et conditions acoustiques ; conserver un test avec locuteurs non vus.
6. Faire évaluer les réponses anonymisées par au moins deux locuteurs tunisiens, arbitrer les désaccords et préciser quelles régions et quels registres ont été couverts.

Mesures : exactitude intention ; correspondance exacte zone/durée/condition ; couverture des demandes multiples ; taux de clarification ; faux déclenchements ; exactitude factuelle ; respect du dialecte et naturel notés séparément ; WER/CER vocal ; exactitude sémantique de bout en bout ; latence et coût. Publier les effectifs et intervalles d’incertitude.

Objectifs de recette à discuter : ≥95 % d’interprétations correctes sur le domaine couvert, naturel médian ≥4/5 selon humains, aucun faux déclenchement observé dans la batterie critique. Ce sont des cibles, pas des performances actuelles. Zéro erreur observée sur un test fini n’est pas une garantie de risque nul ou de maîtrise universelle.

## 7. Gouvernance des données

Tenir un registre des sources, licences, restrictions, versions, provenance humaine/synthétique et consentements. Ne pas aspirer des messages privés. Ne pas réutiliser des vocaux pour l’entraînement sans autorisation explicite distincte de la transcription. Retirer les données personnelles ; documenter les durées de conservation. Vérifier chaque licence au niveau de la version réellement utilisée, y compris les conditions académiques et de redistribution.

## 8. Ce qui a réellement été réalisé ici

Recherche et lecture de publications primaires sur les instructions tunisiennes, l’Arabizi, la lexicographie et la compréhension vocale. Diagnostic du code de Smart Irrigation et définition d’un protocole d’amélioration vérifiable. Aucun corpus tiers importé dans le produit, aucun modèle entraîné, aucun score linguistique nouveau mesuré, aucun appel Groq réel effectué pour cette recherche. La mise en œuvre de cette architecture reste un travail distinct.
