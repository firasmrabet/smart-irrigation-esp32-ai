#pragma once
// Copy to config.h, edit locally. Never commit real secrets.
#define WIFI_SSID "YOUR_WIFI"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
// Computer's LAN IP, not localhost. Use a private trusted LAN only.
#define SERVER_URL "http://192.168.1.50:8000"
#define DEVICE_TOKEN "replace-with-device-secret-min-16-chars"
// Start without water and without pump power. Keep dry run until integration tests pass.
#define DRY_RUN true
#define CALIBRATION_CONFIRMED false
#define ENABLE_FLOAT_SWITCH false
#define ENABLE_STOP_BUTTON false
// Set true ONLY after safe reservoir level and a physical pump cutoff have been checked.
// Without float switch this is an operator assumption, not a measured level.
#define MANUAL_TANK_CONFIRMED false
// false = accepte DHT22 absent/defectueux (envoie 0 C / 0 % sans bloquer les sondes de sol)
// true  = exige un DHT22 fonctionnel pour autoriser l'arrosage
#define DHT_REQUIRED false
// true  = relais/MOSFET actif a l'etat HIGH (3.3 V = pompe ON, 0 V = pompe OFF)
// false = module relais actif a l'etat LOW  (0 V = pompe ON, 3.3 V = pompe OFF)
#define PUMP_ACTIVE_HIGH true
// Plage ADC brute valide (0..4050 convient aux sondes resistives DFRobot V2 ou 0 = tres sec)
#define SOIL_RAW_MIN 0
#define SOIL_RAW_MAX 4050
#define SOIL1_DRY 3000
#define SOIL1_WET 1400
#define SOIL2_DRY 3000
#define SOIL2_WET 1400
#define ZONE1_ANGLE 45
#define ZONE2_ANGLE 135
#define PIN_SOIL1 32
#define PIN_SOIL2 33
#define PIN_DHT 4
#define PIN_SERVO 18
#define PIN_PUMP 23
#define PIN_FLOAT 27
#define PIN_STOP 26
