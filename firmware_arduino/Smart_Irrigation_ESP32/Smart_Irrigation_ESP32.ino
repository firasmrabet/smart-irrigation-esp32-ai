#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <DHTesp.h>
#include <Preferences.h>
#include "config.h"

// Network I/O runs on a different FreeRTOS task. Local pump timeout never waits for HTTP.
struct Command { uint64_t id; bool stop; bool orient; int zone; uint32_t durationMs; };
struct Snapshot { float z1=0,z2=0,temp=0,humidity=0; bool valid1=false,valid2=false,tank=false,emergency=false; uint64_t id=0; int phase=0; int nozzleZone=0; };
// phases: idle, positioning, watering, completed, stopped, rejected, oriented
const char* phases[]={"idle","positioning","watering","completed","stopped","rejected","oriented"};
QueueHandle_t commands;
portMUX_TYPE mux=portMUX_INITIALIZER_UNLOCKED;
Snapshot shared;
volatile uint32_t lastServerContact=0;
volatile int lastHttpCode=0;
Servo nozzle; DHTesp dht;
uint64_t currentId=0; int phase=0,currentZone=0; bool latched=false;
uint32_t phaseStart=0,durationMs=0,lastRead=0,lastEnd[2]={0,0},budget=0,servoDetachAt=0;
Snapshot sensors;

void moveNozzle(int angle){
  if(!nozzle.attached()){
    nozzle.setPeriodHertz(50);
    nozzle.attach(PIN_SERVO,500,2400);
  }
  nozzle.write(angle);
  servoDetachAt=millis()+800; // Coupe le PWM apres positionnement : evite le courant de blocage pendant l'arrosage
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
  pump(false);
  if((phase==1||phase==2)&&currentZone>=1&&currentZone<=2)lastEnd[currentZone-1]=millis();
  moveNozzle(NEUTRAL_ANGLE);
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
      sensors.temp=0.0f;
      sensors.humidity=0.0f;
      if(DHT_REQUIRED){sensors.valid1=false;sensors.valid2=false;}
    }
  }

  Serial.printf("raw1=%d raw2=%d | soil1=%.1f%%(%d) soil2=%.1f%%(%d) | T=%.1fC H=%.0f%%(dht=%s err=%d) | WiFi=%d(%ddBm) HTTP=%d DRY_RUN=%d\n",
    r1,r2,sensors.z1,sensors.valid1,sensors.z2,sensors.valid2,sensors.temp,sensors.humidity,
    dhtOk?"OK":"FALLBACK",(int)dht.getStatus(),WiFi.status()==WL_CONNECTED?1:0,WiFi.RSSI(),lastHttpCode,DRY_RUN);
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
    vTaskDelay(pdMS_TO_TICKS((s.phase==1||s.phase==2)?1500:600));
  }
}

void setup(){
  pump(false); // default OFF before network / peripherals
  Serial.begin(115200);
  Serial.printf("Smart Irrigation boot | Pins: SOIL1=%d SOIL2=%d DHT=%d SERVO=%d PUMP=%d\n",
    PIN_SOIL1,PIN_SOIL2,PIN_DHT,PIN_SERVO,PIN_PUMP);
  if(ENABLE_FLOAT_SWITCH)pinMode(PIN_FLOAT,INPUT_PULLUP);
  if(ENABLE_STOP_BUTTON)pinMode(PIN_STOP,INPUT_PULLUP);
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_SOIL1,ADC_11db);
  analogSetPinAttenuation(PIN_SOIL2,ADC_11db);
  moveNozzle(NEUTRAL_ANGLE);
  dht.setup(PIN_DHT,DHTesp::DHT22);
  commands=xQueueCreate(1,sizeof(Command));
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID,WIFI_PASSWORD);
  xTaskCreatePinnedToCore(networkTask,"network",10000,nullptr,1,nullptr,0);
}

void loop(){
  uint32_t now=millis();
  if(servoDetachAt&&(int32_t)(now-servoDetachAt)>=0){nozzle.detach();servoDetachAt=0;}
  sensors.tank=ENABLE_FLOAT_SWITCH?(digitalRead(PIN_FLOAT)==LOW):MANUAL_TANK_CONFIRMED;
  bool physicalStop=ENABLE_STOP_BUTTON&&(digitalRead(PIN_STOP)==HIGH);
  if(physicalStop)latched=true;
  if(now-lastRead>=2500){readSensors();lastRead=now;}
  bool linked=lastServerContact!=0&&(uint32_t)(now-lastServerContact)<10000;
  int prevPhase=phase;
  if((phase==1||phase==2)&&(!linked||!sensors.tank||latched||(currentZone==1?!sensors.valid1:!sensors.valid2)))endCycle(4);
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
      if((phase==1||phase==2)||!linked||!sensors.tank||latched||!valid||!cooled||cmd.durationMs<1000||cmd.durationMs>900000||budget+cmd.durationMs>3600000){
        if(phase!=1&&phase!=2){currentId=cmd.id;phase=5;}
      }else{
        currentId=cmd.id;currentZone=cmd.zone;durationMs=cmd.durationMs;budget+=durationMs;pump(false);
        moveNozzle(currentZone==1?ZONE1_ANGLE:ZONE2_ANGLE);phase=1;phaseStart=now;
      }
    }
  }
  if(phase==1&&now-phaseStart>=1000){phase=2;phaseStart=now;pump(true);}
  if(phase==2&&now-phaseStart>=durationMs)endCycle(3);
  if(phase!=prevPhase)Serial.printf(">>> PHASE=%s\n",phases[phase]);
  sensors.nozzleZone=currentZone;sensors.id=currentId;sensors.phase=phase;sensors.emergency=latched;
  portENTER_CRITICAL(&mux);shared=sensors;portEXIT_CRITICAL(&mux);
  delay(10);
}
