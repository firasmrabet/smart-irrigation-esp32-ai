# Architecture de la livraison

```text
Navigateur React / TypeScript
   ├─ GET /api/state, /samples, /events (toutes les 2 s)
   └─ POST /api/chat, /water, /stop, /rearm
                   │
FastAPI ─ interpréteur local OU LLM JSON optionnel
                   │
        Contrôleur déterministe + verrou asyncio
                   │
            journal / mesures SQLite
                   │
      ┌────────────┴──────────────────┐
   simulation                  ESP32 / HTTP LAN
   tick 1 s                   GET /device/command
                              POST /device/telemetry
                                      │
                      Contrôleur local + tâche réseau séparée
                            servo / MOSFET / capteurs
```

## Cycle

`idle → pending (matériel) → positioning → watering → completed`.
Toute condition dangereuse termine par `stopped` ; une commande impossible peut être `rejected`. Les états « commandé » et « confirmé » sont distingués. Sans capteur de courant/débit/position, l'accusé du firmware ne prouve ni l'angle réel du servo ni le passage effectif de l'eau.

## API principale

| Méthode | Route | Données |
|---|---|---|
| GET | `/api/health` | santé, mode et moteur ; public |
| GET | `/api/state` | mesures, fraîcheur, modes, cycle et limites |
| GET | `/api/events` | 100 derniers événements |
| GET | `/api/samples` | 120 derniers échantillons, environ 6 min |
| POST | `/api/chat` | `message`, `context_zone` optionnel |
| POST | `/api/water` | `zone` 1/2, `duration` 1–10, `conditional` |
| POST | `/api/orient` | `zone` 1/2 ; déplacement sans pompe |
| POST | `/api/stop` | arrêt et verrou opérateur |
| POST | `/api/rearm` | réarmement sous conditions |
| POST | `/api/simulation` | valeurs / défauts, uniquement en simulation |
| GET | `/api/device/command` | dernière commande, uniquement en matériel |
| POST | `/api/device/telemetry` | mesures, validité, phase et identifiant |

Schémas complets : `/docs` et `/openapi.json`. Les données d'action supplémentaires sont interdites par Pydantic. Les jetons sont contrôlés avec comparaison à temps constant. Les clés LLM ne quittent pas le serveur. L'interface React échappe les textes ; pas de rendu HTML arbitraire du chat.

## Périmètre

Un opérateur / un appareil ; pas de planificateur autonome permanent, pas de commande vocale et pas de caméra. Les règles conditionnelles sont évaluées sur demande, pas enregistrées comme des automatisations persistantes. Les échantillons sont limités à 28 800 entrées ; les événements restent dans SQLite. Aucune consommation d'eau en litres n'est affichée sans débitmètre.

## Choix par rapport au cahier des charges

La liaison Wi-Fi est réalisée ici en **HTTP avec accusés**, plutôt qu'avec MQTT envisagé au départ : pas de broker supplémentaire, contrat consultable dans Swagger, tests d'intégration plus simples. Le cœur conversationnel et les protections sont indépendants du transport ; une migration MQTT pourra conserver ces règles. Le cahier des charges devra être actualisé sur ce choix avec l'encadrant.
