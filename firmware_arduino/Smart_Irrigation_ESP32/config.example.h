#pragma once
// =====================================================================
// CONFIG.EXAMPLE.H - Copier ce fichier en "config.h" avant de televerser
// =====================================================================

// === WIFI (2.4 GHz uniquement) ===
#define WIFI_SSID "VOTRE_SSID_WIFI"
#define WIFI_PASSWORD "VOTRE_MOT_DE_PASSE_WIFI"

// IP locale de votre PC/serveur (jamais "localhost" ici)
#define SERVER_URL "http://192.168.1.100:8000"

// Token identique a DEVICE_TOKEN dans le fichier .env du serveur (>= 16 caracteres)
#define DEVICE_TOKEN "REMPLACER_PAR_TOKEN_APPAREIL_16_CARACTERES_MIN"

// === CONTROLE ===
// true  = test a sec (recommande au debut)
// false = arrosage reel (active la pompe)
#define DRY_RUN true

#define CALIBRATION_CONFIRMED true
#define ENABLE_FLOAT_SWITCH false
#define ENABLE_STOP_BUTTON false
#define MANUAL_TANK_CONFIRMED true
#define DHT_REQUIRED false

// Adapter selon votre module relais (true = Actif HIGH, false = Actif LOW)
#define PUMP_ACTIVE_HIGH true

// === CALIBRATION SONDES DE SOL ===
#define SOIL_RAW_MIN 0
#define SOIL_RAW_MAX 4095

#define SOIL1_DRY 300
#define SOIL1_WET 2500

#define SOIL2_DRY 300
#define SOIL2_WET 2500

// === SERVO ===
#define NEUTRAL_ANGLE 90
#define ZONE1_ANGLE 0
#define ZONE2_ANGLE 180

// === BROCHES GPIO (rangee gauche ESP32 DevKit 38 broches) ===
#define PIN_SOIL1 32
#define PIN_SOIL2 33
#define PIN_DHT 25
#define PIN_SERVO 14
#define PIN_PUMP 27
#define PIN_FLOAT 13
#define PIN_STOP 26
