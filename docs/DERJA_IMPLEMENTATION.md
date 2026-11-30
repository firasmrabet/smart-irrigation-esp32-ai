# Smart Irrigation — Couche tunisienne augmentée, implémentation v1

## Ce qui est réellement livré

Une couche hybride de compréhension du domaine, sans dépendance ML additionnelle : normalisation conservatrice, recherche locale d’exemples, prompting contextualisé, garde-fous déterministes et réponses factuelles. Il s’agit de retrieval-augmented prompting (exemples de tâches), pas d’un fine-tuning, d’un grand corpus tunisien ni d’un moteur sémantique universel.

### Pipeline
1. Garder le message original (écrit ou transcrit).
2. Produire une copie normalisée : variantes fréquentes, signes diacritiques et chiffres arabes ; ne jamais substituer les chiffres à l’intérieur d’un mot ni effacer les nombres de paramètres.
3. Détecter les constructions sensibles : négation, question « najem… ? », programmation différée non supportée, autocorrection ambiguë.
4. Récupérer jusqu’à cinq exemples proches dans `backend/data/derja_examples.json`, par cosinus sur trigrammes de caractères. Aucun appel externe pour cette recherche.
5. Envoyer original, normalisé, zone de contexte, sujet précédent et exemples au même appel structuré Groq, si configuré. Similarité n’est pas confiance ; aucun seuil de similarité ne déclenche une action.
6. Revalider toute proposition d’action avec le parseur explicite et le contrôleur. Zone, durée et condition contradictoires provoquent le recours au résultat local. Une question de conseil ne devient pas un arrosage.
7. Répondre avec les faits du contrôleur et des phrases tunisiennes. Les réponses de clarification distinguent les motifs, plutôt que réafficher systématiquement les capacités.
8. Exposer un panneau « Compréhension » : normalisation, exemples récupérés et garde-fou. Aucun score de confiance artificiel.

## Corpus et limites

42 exemples originaux rédigés pour le projet, avec intentions/paramètres et contre-exemples de sécurité. Ils ne sont ni extraits de TArC/TUNIZI ni validés par un panel de locuteurs. Aucun corpus tiers redistribué. Les tests comportent aussi des variantes de ces exemples : les scores ne sont pas ceux d’un test linguistique indépendant et ne doivent pas être présentés comme tels.

Les règles locales couvrent davantage de formulations et restent utilisables sans clé. Avec une clé configurée, les exemples récupérés guident le LLM. Sans clé, le panneau n’implique pas qu’un LLM ait été appelé : le badge moteur indique le traitement local.

## Contexte

Le client transmet le sujet précédent (`context_intent`) en plus de la zone/langue. « w thenya ? » après une lecture de sol ou un conseil devient une lecture de la zone 2. Ce mécanisme n’est pas une mémoire conversationnelle générale ; il n’autorise jamais à répéter implicitement un arrosage. Le contexte fourni par le navigateur est non fiable et ne contourne pas les contrôles.

## Voix

Le prompt Whisper inclut le vocabulaire d’irrigation tunisien, les négations et le code-switching, sans consigne de traduire. Les segments avec probabilité de silence intermédiaire demandent désormais aussi une relecture. Cela ne garantit pas la transcription correcte. La transcription reste visible ; les actions vocales nécessitent toujours une confirmation à usage unique valable 60 s. Import audio et diagnostic de refus de micro conservés.

Le système n’inclut pas de voix de synthèse tunisienne : « répondre en derja » désigne ici la réponse textuelle, à partir d’une entrée écrite ou vocale.

## Coût et fonctionnement gratuit

Normalisation, index, recherche et réponses locales n’utilisent aucun service payant. Pas d’API embeddings ni de base vectorielle hébergée. Les démonstrations enrichissent l’appel de compréhension existant, donc ajoutent des tokens même sans ajouter d’appel. Groq texte et transcription restent soumis à la tarification et aux quotas du compte ; gratuit ne signifie pas illimité. Aucun crédit ni appel réel dépensé pour les tests fournis.

## Validation exécutée

- 205 tests backend PASS, dont 36 nouveaux cas de domaine/retrieval/contexte/sécurité ; un avertissement de dépréciation de TestClient.
- Build TypeScript/Vite PASS.
- Chromium : parcours de huit messages avec graphies, conseil, suivi « w thenya », négation, programmation non supportée, mélange français, arabe, changement anglais et panneau d’explication PASS ; zéro erreur JavaScript.
- Parcours vocal avec recorder/transcription simulés PASS ; permission refusée/import de fichier simulé PASS ; alternance de langues PASS.
- Test fournisseur mocké : les exemples atteignent bien l’appel LLM avec schéma strict. Aucun appel Groq réel ni mesure de précision sur voix réelle.

Les 205 tests sont une validation de logiciel et de cas connus, pas « 100 % de toute la derja ». Aucun fine-tuning ni classement de modèles n’a été effectué.

## Démonstration honnête devant le professeur

1. Préciser le mode **simulation** et montrer les sondes simulées : zone 1 sèche, zone 2 humide.
2. Écrire `3slema 9adesh skhana?` : température de la station.
3. Écrire `anehi zouna lezem nes9iwha?` : conseil, sans action.
4. Écrire `w thenya?` : continuité de lecture sur la zone 2.
5. Écrire `ma tes9ich zone 1` : négation comprise, aucune nouvelle action.
6. Écrire `es9i zone 1 ghodwa` : limite de programmation explicitée, pas de fausse promesse.
7. Ouvrir « Compréhension » pour expliquer les exemples récupérés et le contrôle des faits.
8. Avec une clé Groq fonctionnelle et le micro autorisé dans un onglet direct : essayer un vrai vocal. Montrer la transcription, puis la confirmation d’une action. Ne pas annoncer ce test comme validé avant l’essai.
9. Montrer le badge du moteur : ne pas appeler « LLM réel » un traitement local.

Les contre-exemples, limites explicites et absence de fausses actions font partie de la qualité du projet, pas des défauts à dissimuler.
