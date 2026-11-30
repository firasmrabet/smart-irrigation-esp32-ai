# Intégration du prototype réel

## 1. Vérifications électriques — sans eau, pompe hors alimentation

Faire valider le montage réel par l'encadrant. La configuration présume une pompe 5 V et un module MOSFET actif HIGH, pilotable à 3,3 V. La pompe et le servo utilisent une alimentation externe dimensionnée, pas une sortie GPIO ni 3V3. Relier les masses selon le schéma validé ; ne pas coupler le +5 V externe avec la sortie USB/5V de la carte. Vérifier protection inductive, polarités, découplage et coupure physique de la pompe.

| Fonction | GPIO de référence |
|---|---:|
| Sonde 1, sortie analogique 0–3,3 V | 32 / ADC1 |
| Sonde 2, sortie analogique 0–3,3 V | 33 / ADC1 |
| DHT22 DATA (rappel à 3,3 V si nécessaire) | 4 |
| Servo, signal uniquement | 18 |
| MOSFET, signal uniquement | 23 |
| Flotteur optionnel, contact sec vers GND | 27 |
| Bouton NC optionnel, contact vers GND | 26 |

Les contacts utilisent INPUT_PULLUP. Flotteur : fermé si niveau suffisant. Bouton NC : ouverture = arrêt. Le bouton GPIO reste un arrêt logiciel, pas une coupure de puissance. Une résistance matérielle de rappel maintient le MOSFET OFF pendant le démarrage de l'ESP32. Ne pas immerger le haut électronique des sondes.

## 2. Démarrer le serveur sur ton ordinateur

Copier `.env.example` vers `.env`, choisir des secrets différents (au moins 16 caractères ; recommandation 32 caractères aléatoires) :

```ini
DEVICE_MODE=hardware
OPERATOR_TOKEN=un_secret_operateur_aleatoire
DEVICE_TOKEN=un_autre_secret_appareil_aleatoire
CHAT_PROVIDER=rules
```

Génération possible : `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
Lancer `./run.sh` ou `./run.ps1`. Ne pas utiliser `--workers` supérieur à 1. Autoriser le port 8000 dans le pare-feu uniquement sur le LAN privé. Trouver l'IP locale de l'ordinateur : `ipconfig` sous Windows ou `ip addr` sous Linux.

L'application demandera la clé opérateur dans **Configuration**. La clé appareil ne doit jamais être saisie dans l'interface. Ne pas utiliser l'URL de l'aperçu Arena pour commander le montage : le serveur doit être sur le LAN de l'ESP32.

## 3. Configurer le firmware

Installer VS Code + PlatformIO, ou `pip install platformio`.

```bash
cp firmware/include/config.example.h firmware/include/config.h
```

Éditer `config.h` :
- `WIFI_SSID`, `WIFI_PASSWORD` ;
- `SERVER_URL` : `http://IP_LOCALE_ORDINATEUR:8000` (jamais `localhost` dans l'ESP32) ;
- `DEVICE_TOKEN` identique au serveur ;
- **conserver `DRY_RUN true`** et pompe débranchée ;
- laisser `CALIBRATION_CONFIRMED false` jusqu'à calibration ;
- activer les options flotteur / bouton uniquement si câblées et testées.

Sans flotteur, `MANUAL_TANK_CONFIRMED` reste false par défaut et bloque l'arrosage. Il peut être mis à true seulement après vérification manuelle du niveau et de la coupure physique. L'interface indique alors que ce niveau n'est pas mesuré.

```bash
pio run -d firmware
pio run -d firmware -t upload
pio device monitor -b 115200
```

La compilation a été validée dans le sandbox. Le téléversement dépend du port USB et du pilote de ta carte. Le firmware est limité aux ESP32 classiques à double cœur visés par `esp32dev`.

## 4. Calibrer les deux sondes

Lire `raw1` et `raw2` dans le moniteur série, dans le substrat sec puis dans le même substrat humide et drainé. Reporter séparément `SOIL1_DRY`, `SOIL1_WET`, `SOIL2_DRY`, `SOIL2_WET`. Ne pas inventer ces valeurs et ne pas utiliser 3000/1400 sans mesure. Mettre ensuite `CALIBRATION_CONFIRMED true` et téléverser.

Les sondes doivent être alimentées et fournir des sorties compatibles 3,3 V. La validation logicielle se limite à une plage plausible ADC : **un fil analogique débranché peut flotter et ne sera pas toujours détecté**. Ajouter un diagnostic électrique adapté si une détection fiable est requise. Une lecture DHT invalide rend les sondes logiquement invalides par précaution.

## 5. Régler l'orientation, toujours à sec

Fixer légèrement l'extrémité du tuyau sur le bras du servo ; garder une boucle souple. Régler `ZONE1_ANGLE` et `ZONE2_ANGLE` pour viser les pots. Le firmware utilise ces angles locaux, pas l'angle reçu du serveur. Modifier aussi l'affichage du contrôleur si les angles retenus diffèrent. Le servo se positionne au démarrage : mains et tuyau hors de sa course.

Avec calibration et niveau confirmés, lancer une impulsion de 1 seconde. En `DRY_RUN`, la séquence et le servo fonctionnent mais la sortie pompe reste LOW. L'interface affiche « ESP32 en essai à sec ».

## 6. Essai avec eau, sous surveillance

Après validation du câblage et du pointage, remplir le réservoir, installer le bac de récupération, vérifier la coupure physique. Mettre `DRY_RUN false`, téléverser, puis alimenter la branche pompe dans de bonnes conditions. Commencer par **1 seconde**, une seule zone à la fois, et vérifier le débit réel ainsi que l'absence de fuite et de siphonnage après arrêt. Adapter l'hydraulique si l'eau continue de couler pompe coupée.

Tester dans cet ordre : zone 1, zone 2, condition « si sec », stop logiciel, coupure physique, défaut niveau si flotteur, coupure Wi-Fi. Attendre 15 s après chaque cycle pour la même zone. Aucun test de perte de liaison ne remplace la coupure physique.

## 7. Contrat et sécurité réseau

- L'ESP32 publie la télémétrie et interroge les commandes en HTTP.
- Chaque commande a un identifiant monotone ; le dernier reçu est conservé en NVS avant exécution (anti-rejeu après redémarrage).
- Une commande d'arrosage reçue plus de 4 s après émission est ignorée. Un stop est accepté indépendamment de l'âge.
- Un ordre d'arrêt initial est émis au démarrage du serveur matériel.
- Le serveur affiche `pending`, puis `positioning` / `watering` uniquement après télémétrie correspondante.
- Les commandes sont bornées à 10 s, 60 s par session et 15 s d'attente par zone, côté serveur ET firmware.
- Le contrôle de pompe tourne séparément de la tâche réseau ; la perte de télémétrie confirmée coupe localement après environ 6 s maximum, ou à la fin de l'impulsion si plus tôt.
- Le serveur refuse les mesures de plus de 8 s et ordonne un stop sur défaut.
- Après un stop logiciel, le réarmement matériel exige l'accusé `stopped`. Un bouton physique GPIO déclenché verrouille localement jusqu'à relâchement et redémarrage contrôlé de la carte.
- L'état de cycle est conservateur : les durées demandées sont débitées du budget même en cas d'arrêt anticipé.

Cette protection logicielle n'est pas certifiée. HTTP sans TLS est réservé au laboratoire sur LAN de confiance.
