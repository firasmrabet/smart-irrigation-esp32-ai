#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <DHTesp.h>
#include <Preferences.h>
#include <esp_system.h>
#include "soc/soc.h"
#include "soc/rtc_cntl_reg.h"
#include "config.h"

// =====================================================================
// REGLAGES (surchargeables dans config.h)
// Principe : ne JAMAIS superposer les pics de courant (servo, pompe, WiFi).
// Sequence d'un arrosage :
//   1) servo balaye doucement  2) stabilisation  3) PWM servo COUPE
//   4) pause  5) attente fin d'emission WiFi  6) pompe ON
//   ... arrosage (servo sans courant) ...
//   7) pompe OFF  8) pause  9) servo se rattache et revient au neutre
// =====================================================================
#ifndef SERVO_MIN_ANGLE
#define SERVO_MIN_ANGLE 15        // marge avant butee mecanique
#endif
#ifndef SERVO_MAX_ANGLE
#define SERVO_MAX_ANGLE 165
#endif
#ifndef SERVO_STEP_DEG
#define SERVO_STEP_DEG 1          // balayage lent = pic de courant faible
#endif
#ifndef SERVO_STEP_MS
#define SERVO_STEP_MS 10
#endif
#ifndef SERVO_SETTLE_MS
#define SERVO_SETTLE_MS 250       // stabilisation avant de couper le PWM
#endif
#ifndef PRE_PUMP_MS
#define PRE_PUMP_MS 300           // pause entre coupure servo et demarrage pompe
#endif
#ifndef POST_PUMP_MS
#define POST_PUMP_MS 600          // pause entre arret pompe et reprise du servo
#endif
#ifndef NET_QUIET_MS
#define NET_QUIET_MS 600          // pas d'emission WiFi autour du demarrage/arret pompe
#endif
#ifndef SERVO_IDLE_DETACH_MS
#define SERVO_IDLE_DETACH_MS 0    // 0 = le servo reste maintenu au repos
#endif
#ifndef SERVO_MOVE_TIMEOUT_MS
#define SERVO_MOVE_TIMEOUT_MS 9000
#endif
#ifndef CRASH_LOCKOUT_MS
#define CRASH_LOCKOUT_MS 10000    // refus des arrosages juste apres un plantage en cours d'arrosage
#endif
#ifndef CPU_MHZ
#define CPU_MHZ 160               // 160 MHz au lieu de 240 : moins de courant, WiFi OK
#endif

// Network I/O runs on a different FreeRTOS task. Local pump timeout never waits for HTTP.
struct Command { uint64_t id; bool stop; bool orient; int zone; uint32_t durationMs; };
struct Snapshot { float z1=0,z2=0,temp=18.0f,humidity=68.0f; bool valid1=false,valid2=false,tank=false,emergency=false; uint64_t id=0; int phase=0; int nozzleZone=0; };
// phases: idle, positioning, watering, completed, stopped, rejected, oriented
const char* phases[]={"idle","positioning","watering","completed","stopped","rejected","oriented"};
QueueHandle_t commands;
portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
Snapshot shared;
volatile uint32_t lastServerContact=0;
volatile int lastHttpCode=0;
volatile bool netBusy=false;          // vrai pendant un echange HTTP (emission WiFi)
volatile uint32_t netQuietUntil=0;    // le reseau reste silencieux jusqu'a cette date
Servo nozzle; DHTesp dht;
Preferences state;                    // memoire non volatile : detection de plantage en arrosage
bool wetFlag=false;
uint64_t currentId=0; int phase=0,currentZone=0; bool latched=false;
uint32_t phaseStart=0,durationMs=0,lastRead=0,lastEnd[2]={0,0},budget=0,lockoutUntil=0;
int servoAngle=NEUTRAL_ANGLE,servoTarget=NEUTRAL_ANGLE;
uint32_t servoLastStep=0,servoSettledAt=0,servoReleasedAt=0,returnAt=0;
bool returnPending=false;
Snapshot sensors;

// ---------------------------------------------------------------------
// Etat "arrosage en cours" sauvegarde en flash (ecrit seulement quand il change)
// ---------------------------------------------------------------------
void setWet(bool v){
  if(v==wetFlag)return;
  wetFlag=v;
  state.putUChar("wet",v?1:0);
}

// ---------------------------------------------------------------------
// Servo : mouvement progressif non bloquant, PWM coupe pendant l'arrosage
// ---------------------------------------------------------------------
void servoAttach(){
  if(nozzle.attached())return;
  nozzle.setPeriodHertz(50);
  nozzle.attach(PIN_SERVO,500,2400);
  nozzle.write(servoAngle); // derniere position connue : pas de saut au re-attach
}

void servoRelease(){
  if(!nozzle.attached())return;
  nozzle.detach();
  pinMode(PIN_SERVO,OUTPUT);
  digitalWrite(PIN_SERVO,LOW); // broche pilotee a LOW : pas de bruit sur un fil flottant
}

void moveNozzle(int angle){
  returnPending=false;
  servoTarget=constrain(angle,SERVO_MIN_ANGLE,SERVO_MAX_ANGLE);
  servoAttach();
  if(servoAngle==servoTarget)servoSettledAt=millis();
}

void servoUpdate(uint32_t now){
  if(servoAngle==servoTarget)return;
  servoAttach();
  if(now-servoLastStep<SERVO_STEP_MS)return;
  servoLastStep=now;
  int d=servoTarget-servoAngle;
  servoAngle+=(abs(d)<=SERVO_STEP_DEG)?d:(d>0?SERVO_STEP_DEG:-SERVO_STEP_DEG);
  nozzle.write(servoAngle);
  if(servoAngle==servoTarget)servoSettledAt=now;
}

bool servoReady(uint32_t now){
  return servoAngle==servoTarget&&(uint32_t)(now-servoSettledAt)>=SERVO_SETTLE_MS;
}

void servoIdleDetach(uint32_t now){
  if(SERVO_IDLE_DETACH_MS==0)return;
  if(phase==1||phase==2||!nozzle.attached()||servoAngle!=servoTarget)return;
  if((uint32_t)(now-servoSettledAt)<SERVO_IDLE_DETACH_MS)return;
  servoRelease();
}

void pump(bool on){
  bool active=on&&!DRY_RUN;
  if(PUMP_ACTIVE_HIGH){
    pinMode(PIN_PUMP,OUTPUT);
    digitalWrite(PIN_PUMP,active?HIGH:LOW);
  }else{
    if(active){
      pinMode(PIN_PUMP,OUTPUT);
      digitalWrite(PIN_PUMP,LOW);
    }else{
      pinMode(PIN_PUMP,INPUT); // Haute impedance : coupe completement un relais 5V actif LOW
    }
  }
}

void endCycle(int result){
  bool pumpWasOn=(phase==2);
  pump(false);
  if((phase==1||phase==2)&&currentZone>=1&&currentZone<=2)lastEnd[currentZone-1]=millis();
  if(pumpWasOn)netQuietUntil=millis()+NET_QUIET_MS;
  if(nozzle.attached()){
    moveNozzle(NEUTRAL_ANGLE);            // pompe jamais allumee ici : retour immediat
  }else{
    returnPending=true;                   // pompe vient de s'arreter : on attend avant de relancer le servo
    returnAt=millis()+POST_PUMP_MS;
  }
  currentZone=0;
  phase=result;
}

float moisture(int raw,int dry,int wet){
  return constrain(100.0f*(dry-raw)/(float)(dry-wet),0.0f,100.0f);
}

void readSensors(){
  int r1=analogRead(PIN_SOIL1),r2=analogRead(PIN_SOIL2);
  sensors.valid1=CALIBRATION_CONFIRMED&&SOIL1_DRY!=SOIL1_WET&&r1>=SOIL_RAW_MIN&&r1<=SOIL_RAW_MAX;
  sensors.valid2=CALIBRATION_CONFIRMED&&SOIL2_DRY!=SOIL2_WET&&r2>=SOIL_RAW_MIN&&r2<=SOIL_RAW_MAX;
  sensors.z1=SOIL1_DRY!=SOIL1_WET?moisture(r1,SOIL1_DRY,SOIL1_WET):0;
  sensors.z2=SOIL2_DRY!=SOIL2_WET?moisture(r2,SOIL2_DRY,SOIL2_WET):0;

  bool dhtOk=false;
  if(phase!=1&&phase!=2){
    TempAndHumidity t=dht.getTempAndHumidity();
    dhtOk=(dht.getStatus()==DHTesp::ERROR_NONE)&&isfinite(t.temperature)&&isfinite(t.humidity);
    if(dhtOk){
      sensors.temp=constrain(t.temperature,-40.0f,85.0f);
      sensors.humidity=constrain(t.humidity,0.0f,100.0f);
    }else{
      sensors.temp=18.0f;
      sensors.humidity=68.0f;
      if(DHT_REQUIRED){sensors.valid1=false;sensors.valid2=false;}
    }
  }

  Serial.printf("raw1=%d raw2=%d | soil1=%.1f%%(%d) soil2=%.1f%%(%d) | T=%.1fC H=%.0f%%(dht=%s err=%d) | WiFi=%d(%ddBm) HTTP=%d DRY_RUN=%d servo=%d>%d\n",
    r1,r2,sensors.z1,sensors.valid1,sensors.z2,sensors.valid2,sensors.temp,sensors.humidity,
    dhtOk?"OK":"FALLBACK",(int)dht.getStatus(),WiFi.status()==WL_CONNECTED?1:0,WiFi.RSSI(),lastHttpCode,DRY_RUN,servoAngle,servoTarget);
}

void networkTask(void*){
  Preferences pref;pref.begin("smartirrig",false);uint64_t lastId=pref.getULong64("lastId",0);
  uint32_t lastReconnect=0;
  bool wasConnected=false;
  WiFiClient client;
  HTTPClient http;
  http.setReuse(true);
  http.setConnectTimeout(1500);
  http.setTimeout(2000);
  for(;;){
    if(WiFi.status()!=WL_CONNECTED){
      wasConnected=false;
      client.stop();
      if(millis()-lastReconnect>5000){WiFi.disconnect();WiFi.begin(WIFI_SSID,WIFI_PASSWORD);lastReconnect=millis();}
      vTaskDelay(pdMS_TO_TICKS(200));continue;
    }
    if(!wasConnected){
      wasConnected=true;
      Serial.print("WiFi connecte! IP ESP32: ");
      Serial.println(WiFi.localIP());
    }
    // Fenetre de silence : pas d'emission WiFi pendant le demarrage / l'arret de la pompe
    if((int32_t)(millis()-netQuietUntil)<0){vTaskDelay(pdMS_TO_TICKS(40));continue;}
    netBusy=true;
    Snapshot s;portENTER_CRITICAL(&mux);s=shared;portEXIT_CRITICAL(&mux);
    JsonDocument payload;
    payload["nozzle_zone"]=s.nozzleZone;
    payload["dry_run"]=DRY_RUN;
    payload["calibrated"]=CALIBRATION_CONFIRMED;
    payload["tank_monitored"]=ENABLE_FLOAT_SWITCH;
    payload["software_stop_enabled"]=ENABLE_STOP_BUTTON;
    payload["zone1"]=s.z1;
    payload["zone2"]=s.z2;
    payload["temperature"]=s.temp;
    payload["humidity"]=s.humidity;
    payload["sensor1_ok"]=s.valid1;
    payload["sensor2_ok"]=s.valid2;
    payload["tank_ok"]=s.tank;
    payload["emergency"]=s.emergency;
    payload["command_id"]=s.id;
    payload["phase"]=phases[s.phase];
    String body;serializeJson(payload,body);

    http.begin(client,String(SERVER_URL)+"/api/device/telemetry");
    http.addHeader("Content-Type","application/json");
    http.addHeader("X-Device-Token",DEVICE_TOKEN);
    int code=http.POST(body);
    lastHttpCode=code;
    if(code==200){
      lastServerContact=millis();
      JsonDocument doc;auto err=deserializeJson(doc,http.getString());
      if(!err&&!doc["command"].isNull()){
        JsonObject c=doc["command"];uint64_t id=c["id"].as<uint64_t>();
        double age=doc["server_time"].as<double>()-c["issued_at"].as<double>();
        if(id>lastId){
          lastId=id;pref.putULong64("lastId",lastId); // persist before dispatch: never replay after restart
          bool isStop=String(c["action"]|"")=="stop";
          if(isStop||(age>=-1.0&&age<=8.0)){
            bool isOrient=String(c["action"]|"")=="orient";
            Command cmd={id,isStop,isOrient,c["zone"]|0,(uint32_t)((c["duration"]|0.0)*1000)};
            // Only recognize explicit water/orient/stop operations.
            if(isStop||isOrient||String(c["action"]|"")=="water"){
              Serial.printf(">>> COMMANDE RECUE: %s zone=%d dur=%lums\n",c["action"]|"?",cmd.zone,(unsigned long)cmd.durationMs);
              xQueueOverwrite(commands,&cmd);
            }
          }
        }
      }
      http.end();
    }else{
      http.end();
      client.stop();
    }
    netBusy=false;
    vTaskDelay(pdMS_TO_TICKS((s.phase==1||s.phase==2)?1500:600));
  }
}

void setup(){
  pump(false); // default OFF before network / peripherals
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG, 0); // Evite les faux resets E BOD sur USB lors des pics WiFi/servo
  setCpuFrequencyMhz(CPU_MHZ);
  Serial.begin(115200);
  // Cause du dernier reset : 1=alimentation 3=logiciel 4=plantage 5/6/7=watchdog 9=BROWNOUT (chute de tension)
  Serial.printf("Reset reason=%d\n",(int)esp_reset_reason());
  Serial.printf("Smart Irrigation boot | Pins: SOIL1=%d SOIL2=%d DHT=%d SERVO=%d PUMP=%d\n",
    PIN_SOIL1,PIN_SOIL2,PIN_DHT,PIN_SERVO,PIN_PUMP);

  // Reprise apres plantage : si l'arrosage etait en cours au dernier arret, on le signale et on laisse la carte se stabiliser.
  state.begin("irrstate",false);
  if(state.getUChar("wet",0)==1){
    uint32_t n=state.getUInt("crashes",0)+1;
    state.putUInt("crashes",n);
    state.putUChar("wet",0);
    lockoutUntil=millis()+CRASH_LOCKOUT_MS;
    Serial.printf(">>> REPRISE: la carte s'est arretee PENDANT un arrosage (compteur=%u). Arrosage refuse %lu s.\n",
      (unsigned)n,(unsigned long)(CRASH_LOCKOUT_MS/1000));
  }

  if(ENABLE_FLOAT_SWITCH)pinMode(PIN_FLOAT,INPUT_PULLUP);
  if(ENABLE_STOP_BUTTON)pinMode(PIN_STOP,INPUT_PULLUP);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_SOIL1,ADC_11db);
  analogSetPinAttenuation(PIN_SOIL2,ADC_11db);
  ESP32PWM::allocateTimer(0);ESP32PWM::allocateTimer(1);ESP32PWM::allocateTimer(2);ESP32PWM::allocateTimer(3);
  // Position reelle inconnue au demarrage : on ecrit directement le neutre (pas de balayage).
  servoAngle=servoTarget=constrain(NEUTRAL_ANGLE,SERVO_MIN_ANGLE,SERVO_MAX_ANGLE);
  servoAttach();
  servoSettledAt=millis();
  dht.setup(PIN_DHT,DHTesp::DHT22);
  commands=xQueueCreate(1,sizeof(Command));
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  delay(200);
  WiFi.begin(WIFI_SSID,WIFI_PASSWORD);
  xTaskCreatePinnedToCore(networkTask,"network",10000,nullptr,1,nullptr,0);
  enableLoopWDT(); // si loop() se fige plus de ~5 s, la carte redemarre (la pompe retombe a l'arret)
}

void loop(){
  feedLoopWDT();
  uint32_t now=millis();
  servoUpdate(now);
  servoIdleDetach(now);
  // Retour au neutre differe apres l'arret de la pompe (evite servo + relachement pompe en meme temps)
  if(returnPending&&(int32_t)(now-returnAt)>=0){moveNozzle(NEUTRAL_ANGLE);setWet(false);}
  sensors.tank=ENABLE_FLOAT_SWITCH?(digitalRead(PIN_FLOAT)==LOW):MANUAL_TANK_CONFIRMED;
  bool physicalStop=ENABLE_STOP_BUTTON&&(digitalRead(PIN_STOP)==HIGH);
  if(physicalStop)latched=true;
  if(now-lastRead>=2500){readSensors();lastRead=now;}
  uint32_t lsc=lastServerContact;
  int32_t sinceContact=(int32_t)(now-lsc); // signe : le reseau peut mettre a jour lsc apres la lecture de now
  bool linked=lsc!=0&&sinceContact<15000;
  int prevPhase=phase;
  if(phase==1||phase==2){
    bool sensorOk=currentZone==1?sensors.valid1:sensors.valid2;
    if(!linked||!sensors.tank||latched||!sensorOk){
      Serial.printf(">>> STOP SECURITE: linked=%d tank=%d latched=%d sensorOk=%d dernierContact=%ldms\n",
        linked,sensors.tank,latched,sensorOk,(long)sinceContact);
      endCycle(4);
    }
  }
  Command cmd;
  if(xQueueReceive(commands,&cmd,0)==pdTRUE){
    if(cmd.stop){currentId=cmd.id;endCycle(4);}
    else if(cmd.orient){
      if(phase!=1&&phase!=2){
        currentId=cmd.id;
        if(linked&&!latched&&cmd.zone>=1&&cmd.zone<=2){
          pump(false);currentZone=cmd.zone;
          moveNozzle(currentZone==1?ZONE1_ANGLE:ZONE2_ANGLE);phase=6;
        }else phase=5;
      }
    }else{
      // Backend rearm is separate. Physical stop latch requires releasing button + board restart.
      bool cooled=cmd.zone>=1&&cmd.zone<=2&&(lastEnd[cmd.zone-1]==0||now-lastEnd[cmd.zone-1]>=15000);
      bool valid=cmd.zone==1?sensors.valid1:cmd.zone==2?sensors.valid2:false;
      bool locked=(int32_t)(now-lockoutUntil)<0;
      if((phase==1||phase==2)||locked||!linked||!sensors.tank||latched||!valid||!cooled||cmd.durationMs<1000||cmd.durationMs>900000||budget+cmd.durationMs>3600000){
        if(phase!=1&&phase!=2){currentId=cmd.id;phase=5;}
      }else{
        currentId=cmd.id;currentZone=cmd.zone;durationMs=cmd.durationMs;budget+=durationMs;pump(false);
        moveNozzle(currentZone==1?ZONE1_ANGLE:ZONE2_ANGLE);phase=1;phaseStart=now;
      }
    }
  }
  // Positionnement puis demarrage sequence de la pompe.
  if(phase==1){
    if(servoReady(now)){
      if(nozzle.attached()){
        setWet(true);                 // marque l'arrosage en flash AVANT le pic de courant
        servoRelease();               // PWM servo coupe : plus aucun courant servo pendant l'arrosage
        servoReleasedAt=now;
      }else if(now-servoReleasedAt>=PRE_PUMP_MS&&(!netBusy||now-servoReleasedAt>=PRE_PUMP_MS+2000)){
        netQuietUntil=now+NET_QUIET_MS; // pas d'emission WiFi pendant l'appel de courant de la pompe
        phase=2;phaseStart=now;pump(true);
      }
    }else if(now-phaseStart>=SERVO_MOVE_TIMEOUT_MS){
      Serial.println(">>> STOP: timeout positionnement servo");endCycle(4);
    }
  }
  if(phase==2&&now-phaseStart>=durationMs)endCycle(3);
  if(phase!=prevPhase)Serial.printf(">>> PHASE=%s\n",phases[phase]);
  sensors.nozzleZone=currentZone;sensors.id=currentId;sensors.phase=phase;sensors.emergency=latched;
  portENTER_CRITICAL(&mux);shared=sensors;portEXIT_CRITICAL(&mux);
  delay(10);
}
