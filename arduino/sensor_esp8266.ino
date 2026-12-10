#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <WiFiClientSecure.h>
#include <DHT.h>

// ---------------- PINS ----------------
#define DHTPIN D2
#define DHTTYPE DHT11
#define BUZZER D5
#define IR_PIN D6
#define IR_STABLE_TIME_MS 100

const char* WIFI_SSID = "Shreya";
const char* WIFI_PASSWORD = "12345678";
const char* BACKEND_URL =
  "https://sensor-backend-plxa.onrender.com/api/v1/sensors";

// ---------------- OBJECTS ----------------
DHT dht(DHTPIN, DHTTYPE);
WiFiClientSecure client;
HTTPClient http;

// ---------------- STATE ----------------
float prevTemp = 0;
unsigned long lastSend = 0;
unsigned long lastWifiAttempt = 0;
int lastSentIrState = -1; 
int stableIrState = 0;
int candidateIrState = 0;
unsigned long candidateIrSince = 0;

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  Serial.printf("Connecting to WiFi: %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.setOutputPower(10);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiAttempt = millis();
}

void sendReading(float temperature, float humidity, float predicted, int irDetected) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Reading not sent: WiFi is disconnected.");
    return;
  }

  client.setInsecure();
  client.setTimeout(10000);
  if (!http.begin(client, BACKEND_URL)) {
    Serial.println("ERROR: Could not initialize the backend request.");
    return;
  }

  String payload = "{"
    "\"temperature\":" + String(temperature, 2) + ","
    "\"humidity\":" + String(humidity, 2) + ","
    "\"predicted_temperature\":" + String(predicted, 2) + ","
    "\"ir_detected\":" + (irDetected ? "true" : "false") +
    "}";

  http.addHeader("Content-Type", "application/json");
  http.setTimeout(10000);
  int statusCode = http.POST(payload);

  if (statusCode >= 200 && statusCode < 300) {
    Serial.printf("Reading saved by backend. HTTP %d\n", statusCode);
  } else {
    String response = statusCode > 0 ? http.getString() : http.errorToString(statusCode);
    Serial.printf("ERROR: Backend request failed. HTTP %d: %s\n",
                  statusCode, response.c_str());
  }
  http.end();
}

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
  lastSend = millis();
  delay(3000);
  connectWiFi();
  Serial.println("Sensors and buzzer are active.");
}

// --------------------------------------------------
// LOOP
// --------------------------------------------------
void loop() {
  ESP.wdtFeed();

  if (WiFi.status() == WL_CONNECTED) {
    static bool printedConnected = false;
    if (!printedConnected) {
      Serial.printf("WiFi connected. IP=%s, RSSI=%d dBm\n",
                    WiFi.localIP().toString().c_str(), WiFi.RSSI());
      printedConnected = true;
    }
  } else {
    if (millis() - lastWifiAttempt >= 10000) {
      connectWiFi();
    }
  }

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
    sendReading(t, h, predicted, irDetected);

    if (!isnan(t)) {
      prevTemp = t;
    }
    lastSend = millis();
    lastSentIrState = irDetected; 
  }

  delay(30); 
}
