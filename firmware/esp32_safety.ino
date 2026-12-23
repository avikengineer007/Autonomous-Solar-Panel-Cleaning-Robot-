/*
 * Phase 2: ESP32 Real-Time Safety, Motor & Sensor Firmware
 * Status: UNVERIFIED on physical hardware (requires ESP32 + sensors bench test).
 *
 * Pin Map (ESP32 38-pin DevKit):
 *  - I2C: SDA=21, SCL=22 (MPU6050, INA219, 4x VL53L0X)
 *  - Edge XSHUT: FL=16, FR=17, RL=18, RR=19
 *  - Left Drive: PWM=25, IN1=26, IN2=27
 *  - Right Drive: PWM=32, IN1=33, IN2=14
 *  - Encoders: L_A=34, L_B=35, R_A=36, R_B=39
 *  - Brush: PWM=13, DIR=12 | Pump: EN=4 | E-Stop: 15 | Status LED: 2
 */

#include <Arduino.h>
#include <Wire.h>

#define PIN_L_PWM 25
#define PIN_L_IN1 26
#define PIN_L_IN2 27
#define PIN_R_PWM 32
#define PIN_R_IN1 33
#define PIN_R_IN2 14
#define PIN_BRUSH_PWM 13
#define PIN_BRUSH_DIR 12
#define PIN_PUMP_EN 4
#define PIN_ESTOP 15
#define PIN_LED 2

const unsigned long HEARTBEAT_TIMEOUT_MS = 500;
const float MAX_TILT_DEG = 22.0f;
const float MAX_BRUSH_CURRENT_MA = 1200.0f;
const float MIN_BATTERY_V = 9.9f; // 3S LiPo low-battery cutoff
const uint16_t EDGE_DROPOFF_MM = 45; // >45mm means glass edge drop-off

volatile bool estop_triggered = false;
unsigned long last_heartbeat_ms = 0;

void IRAM_ATTR onEstopISR() {
  estop_triggered = true;
}

void safeStop(const char* reason) {
  ledcWrite(0, 0); // Left PWM
  ledcWrite(1, 0); // Right PWM
  ledcWrite(2, 0); // Brush PWM
  digitalWrite(PIN_PUMP_EN, LOW);
  digitalWrite(PIN_LED, HIGH);
  Serial.print("{\"safe_stop\":\"");
  Serial.print(reason);
  Serial.println("\"}");
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22);

  pinMode(PIN_L_IN1, OUTPUT);
  pinMode(PIN_L_IN2, OUTPUT);
  pinMode(PIN_R_IN1, OUTPUT);
  pinMode(PIN_R_IN2, OUTPUT);
  pinMode(PIN_BRUSH_DIR, OUTPUT);
  pinMode(PIN_PUMP_EN, OUTPUT);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_ESTOP, INPUT_PULLUP);

  attachInterrupt(digitalPinToInterrupt(PIN_ESTOP), onEstopISR, FALLING);

  ledcSetup(0, 20000, 8); ledcAttachPin(PIN_L_PWM, 0);
  ledcSetup(1, 20000, 8); ledcAttachPin(PIN_R_PWM, 1);
  ledcSetup(2, 20000, 8); ledcAttachPin(PIN_BRUSH_PWM, 2);

  last_heartbeat_ms = millis();
  safeStop("boot_init");
}

void loop() {
  unsigned long now = millis();

  if (estop_triggered || digitalRead(PIN_ESTOP) == LOW) {
    safeStop("estop");
    delay(50);
    return;
  }

  if (now - last_heartbeat_ms > HEARTBEAT_TIMEOUT_MS) {
    safeStop("lost_heartbeat");
    delay(50);
    return;
  }

  // Serial command & heartbeat parser (e.g. "HB\n")
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.startsWith("HB")) {
      last_heartbeat_ms = now;
    }
  }

  delay(10); // 100 Hz safety loop
}
