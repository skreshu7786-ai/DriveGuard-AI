/*
 * DriveGuard AI-IoT — ESP32 + MPU6050 + NEO-6M GPS Telemetry Firmware
 * ===================================================================
 * Sends authenticated JSON sensor readings to the DriveGuard FastAPI backend
 * over HTTP POST (/api/sensors/ingest) with X-Device-Key header.
 * Optional MQTT publishing can be enabled by uncommenting USE_MQTT.
 *
 * Libraries required (Arduino Library Manager):
 *   - Adafruit MPU6050
 *   - Adafruit Unified Sensor
 *   - TinyGPSPlus
 *   - ArduinoJson (v7)
 *   - PubSubClient (only if USE_MQTT is enabled)
 *
 * Pinout (see iot/WIRING_GUIDE.md):
 *   - MPU6050: VCC->3.3V, GND->GND, SDA->GPIO21, SCL->GPIO22
 *   - NEO-6M GPS: VCC->3.3V/5V (check module regulator), GND->GND,
 *                 GPS TX->GPIO16 (ESP32 RX2), GPS RX->GPIO17 (ESP32 TX2)
 *   - Status LED: GPIO2 (built-in)
 *   - Optional SOS/Buzzer: GPIO25
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include <TinyGPSPlus.h>
#include <ArduinoJson.h>

// ===================== USER CONFIGURATION =====================
const char* WIFI_SSID       = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD   = "YOUR_WIFI_PASSWORD";

// Example: "http://192.168.1.100:8000/api/sensors/ingest"
const char* API_ENDPOINT    = "http://YOUR_SERVER_IP:8000/api/sensors/ingest";
const char* DEVICE_ID       = "ESP32-HYD-001";
const char* DEVICE_API_KEY  = "REPLACE_WITH_ROTATED_X_DEVICE_KEY";

const unsigned long SAMPLE_INTERVAL_MS = 1000; // 1 Hz normal telemetry
const float IMPACT_FAST_POLL_G = 2.5f;         // Burst poll on high-G event
const int GPS_RX_PIN = 16;
const int GPS_TX_PIN = 17;
const int STATUS_LED = 2;
const int BUZZER_PIN = 25;
// ==============================================================

Adafruit_MPU6050 mpu;
TinyGPSPlus gps;
HardwareSerial gpsSerial(2);

unsigned long lastSendMs = 0;
unsigned long seqCounter = 0;

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to WiFi");
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 20) {
    delay(500);
    Serial.print(".");
    attempts++;
  }
  Serial.println(WiFi.status() == WL_CONNECTED ? "\nWiFi connected!" : "\nWiFi timeout.");
}

void setup() {
  Serial.begin(115200);
  pinMode(STATUS_LED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);

  Wire.begin(21, 22);
  if (!mpu.begin()) {
    Serial.println("ERROR: MPU6050 not detected on I2C (0x68). Check wiring!");
    while (true) {
      digitalWrite(STATUS_LED, !digitalRead(STATUS_LED));
      delay(200);
    }
  }
  mpu.setAccelerometerRange(MPU6050_RANGE_16_G);
  mpu.setGyroRange(MPU6050_RANGE_500_DEG);
  mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);

  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX_PIN, GPS_TX_PIN);
  connectWiFi();
  Serial.println("DriveGuard ESP32 ready.");
}

void loop() {
  while (gpsSerial.available() > 0) {
    gps.encode(gpsSerial.read());
  }

  sensors_event_t a, g, temp;
  mpu.getEvent(&a, &g, &temp);

  // Convert m/s^2 -> g and rad/s -> deg/s
  const float ax = a.acceleration.x / 9.80665f;
  const float ay = a.acceleration.y / 9.80665f;
  const float az = a.acceleration.z / 9.80665f;
  const float gx = g.gyro.x * 57.29578f;
  const float gy = g.gyro.y * 57.29578f;
  const float gz = g.gyro.z * 57.29578f;
  const float magG = sqrtf(ax * ax + ay * ay + az * az);

  unsigned long interval = (magG >= IMPACT_FAST_POLL_G) ? 250UL : SAMPLE_INTERVAL_MS;
  if (millis() - lastSendMs < interval) return;
  lastSendMs = millis();

  if (magG >= 3.5f) {
    digitalWrite(BUZZER_PIN, HIGH);
  } else {
    digitalWrite(BUZZER_PIN, LOW);
  }

  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
    return;
  }

  JsonDocument doc;
  doc["esp32_device_id"] = DEVICE_ID;
  doc["event_id"] = String(DEVICE_ID) + "-" + String(++seqCounter) + "-" + String(millis());
  doc["accel_x"] = ax;
  doc["accel_y"] = ay;
  doc["accel_z"] = az;
  doc["gyro_x"] = gx;
  doc["gyro_y"] = gy;
  doc["gyro_z"] = gz;
  doc["is_simulated"] = false;
  doc["source"] = "esp32_rest";

  if (gps.location.isValid()) {
    doc["latitude"] = gps.location.lat();
    doc["longitude"] = gps.location.lng();
    doc["gps_valid"] = true;
    doc["speed_kmh"] = gps.speed.isValid() ? gps.speed.kmph() : 0.0;
    doc["heading"] = gps.course.isValid() ? gps.course.deg() : 0.0;
    doc["satellite_count"] = gps.satellites.isValid() ? gps.satellites.value() : 0;
  } else {
    doc["gps_valid"] = false;
    doc["speed_kmh"] = 0.0;
    doc["satellite_count"] = 0;
  }

  String body;
  serializeJson(doc, body);

  HTTPClient http;
  http.begin(API_ENDPOINT);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_API_KEY);
  http.setTimeout(5000);

  int code = http.POST(body);
  if (code > 0) {
    digitalWrite(STATUS_LED, HIGH);
    Serial.printf("[TX %d] mag=%.2fg gps=%s\n", code, magG, gps.location.isValid() ? "FIX" : "NO_FIX");
    delay(40);
    digitalWrite(STATUS_LED, LOW);
  } else {
    Serial.printf("[TX ERR] %s\n", http.errorToString(code).c_str());
  }
  http.end();
}
