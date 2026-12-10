#include <DHT.h>

// ---------------- PINS ----------------
#define DHTPIN D2
#define DHTTYPE DHT11
#define BUZZER D5
#define IR_PIN D6
#define IR_STABLE_TIME_MS 100

// ---------------- OBJECTS ----------------
DHT dht(DHTPIN, DHTTYPE);

// ---------------- STATE ----------------
float prevTemp = 0;
unsigned long lastSend = 0;
int lastSentIrState = -1; 
int stableIrState = 0;
int candidateIrState = 0;
unsigned long candidateIrSince = 0;

// --------------------------------------------------
// SETUP
// --------------------------------------------------
void setup() {
  Serial.begin(115200);
  Serial.setDebugOutput(false);
  delay(1000);

  Serial.println();
  Serial.println("==========================");
  Serial.println("ESP8266 started");
  Serial.printf("Firmware boot reason: %s\n", ESP.getResetReason().c_str());
  Serial.println("==========================");

  pinMode(BUZZER, OUTPUT);
  pinMode(IR_PIN, INPUT_PULLUP);

  digitalWrite(BUZZER, LOW);

  dht.begin();
  Serial.println("Standalone mode: sensors and buzzer are active.");
}

// --------------------------------------------------
// LOOP
// --------------------------------------------------
void loop() {
  // ------------------------------------
  // IR SENSOR (ACTIVE LOW FIX)
  // ------------------------------------
  int rawIrDetected = (digitalRead(IR_PIN) == LOW) ? 1 : 0;

  if (rawIrDetected != candidateIrState) {
    candidateIrState = rawIrDetected;
    candidateIrSince = millis();
  }

  if (candidateIrState != stableIrState &&
      millis() - candidateIrSince >= IR_STABLE_TIME_MS) {
    stableIrState = candidateIrState;
    Serial.printf("IR state changed: %s\n",
                  stableIrState ? "DETECTED" : "CLEAR");
  }

  digitalWrite(BUZZER, stableIrState ? HIGH : LOW);
  int irDetected = stableIrState;

  // ------------------------------------
  // READ DATA EVERY 20 SEC OR IMMEDIATELY ON IR TRIGGER
  // ------------------------------------
  bool timeToSendTelemetry = (millis() - lastSend >= 20000);
  bool irStateChanged = (irDetected != lastSentIrState);

  if (timeToSendTelemetry || irStateChanged) {
    Serial.println("\nReading sensors...");

    float h = dht.readHumidity();
    float t = dht.readTemperature();

    if (isnan(h) || isnan(t)) {
      if (isnan(t)) {
        Serial.println("ERROR: DHT11 temperature reading is NaN. Check D2, 3V3, GND, and the pull-up.");
      }
      if (isnan(h)) {
        Serial.println("ERROR: DHT11 humidity reading is NaN. Check D2, 3V3, GND, and the pull-up.");
      }

      Serial.println("WARN: Temporary fallback values are shown; readings are not sensor data.");
      t = (prevTemp == 0) ? 25.0 : prevTemp;
      h = 50.0;
    } else {
      Serial.printf("DHT11: temperature=%.2f C, humidity=%.2f%%\n", t, h);
    }

    float predicted = (prevTemp == 0) ? t : t + (t - prevTemp);
    Serial.printf("Predicted temperature: %.2f C, IR: %s\n",
                  predicted, irDetected ? "DETECTED" : "CLEAR");

    if (!isnan(t)) {
      prevTemp = t;
    }
    lastSend = millis();
    lastSentIrState = irDetected; 
  }

  delay(30); 
}
