#pragma once
// =====================================================================
// CONFIG.H - Configuration locale (non poussee sur GitHub)
// =====================================================================

// === WIFI (2.4 GHz uniquement, pas 5 GHz !) ===
#define WIFI_SSID "TOPNET-XEPYEQ"
#define WIFI_PASSWORD "cw7j4rmy94"

// IP locale du PC
#define SERVER_URL "http://192.168.1.22:8000"

// Token identique a DEVICE_TOKEN dans .env
#define DEVICE_TOKEN "yNaKXn2o7f0PVRZVkr5j4K4JWKOBt7NevsaiXrCslow"

// === CONTROLE ===
#define DRY_RUN false
#define CALIBRATION_CONFIRMED true
#define ENABLE_FLOAT_SWITCH false
#define ENABLE_STOP_BUTTON false
#define MANUAL_TANK_CONFIRMED true
#define DHT_REQUIRED false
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
#define ZONE1_ANGLE 10
#define ZONE2_ANGLE 170

// === BROCHES GPIO (rangee gauche ESP32) ===
#define PIN_SOIL1 32
#define PIN_SOIL2 33
#define PIN_DHT 25
#define PIN_SERVO 14
#define PIN_PUMP 27
#define PIN_FLOAT 13
#define PIN_STOP 26
