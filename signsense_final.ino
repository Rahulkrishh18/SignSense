/*
  SignSense - FINAL Integrated Arduino Sketch
  =============================================
  Combines: MPU6050 (accel+gyro), LCD1602 (parallel), RC522 RFID,
  Joystick (mode select), Active Buzzer, Status LED.

  Libraries needed (Arduino IDE Library Manager):
  - LiquidCrystal        (built-in, no install needed)
  - SPI                  (built-in)
  - MFRC522               (search "MFRC522" by GithubCommunity)
  - Wire                  (built-in, for MPU6050)
*/

#include <LiquidCrystal.h>
#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>

// ---------- Pin definitions (FINAL LOCKED PLAN) ----------
// LCD (parallel)
const int rs = 2, en = 3, d4 = 4, d5 = 5, d6 = 6, d7 = 7;
LiquidCrystal lcd(rs, en, d4, d5, d6, d7);

// RFID (SPI)
#define RFID_SS_PIN  10
#define RFID_RST_PIN 9
MFRC522 rfid(RFID_SS_PIN, RFID_RST_PIN);

// Joystick
#define VRx A0
#define VRy A1
#define SW  A2

// Buzzer
#define BUZZER 8

// Status LED
#define STATUS_LED A3

// MPU6050 I2C address
#define MPU_ADDR 0x68

// ---------- Variables ----------
int16_t ax, ay, az;
unsigned long lastAccelSample = 0;
const int accelInterval = 100; // ms

unsigned long lastLedToggle = 0;
bool ledState = false;
// ledMode: 0 = solid ready, 1 = fast blink (processing), 2 = slow blink (error), 3 = off
int ledMode = 0;

String currentMode = "TRANSLATE";

void setup() {
  Serial.begin(9600);
  Wire.begin();

  // LCD
  lcd.begin(16, 2);
  lcd.print("SignSense v1");
  lcd.setCursor(0, 1);
  lcd.print("Initializing...");

  // Joystick
  pinMode(SW, INPUT_PULLUP);

  // Buzzer
  pinMode(BUZZER, OUTPUT);

  // Status LED
  pinMode(STATUS_LED, OUTPUT);

  // MPU6050 init
  initMPU6050();

  // RFID init
  SPI.begin();
  rfid.PCD_Init();

  delay(1000);
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Mode: Translate");
  ledMode = 0; // ready
  Serial.println("READY");
}

void loop() {
  handleJoystick();
  handleAccelerometer();
  handleRFID();
  handleIncomingSerial();
  updateStatusLED();
}

// ---------- Joystick handling ----------
void handleJoystick() {
  static unsigned long lastMove = 0;
  if (millis() - lastMove < 400) return; // debounce/cooldown

  int xVal = analogRead(VRx);
  int yVal = analogRead(VRy);
  int swVal = digitalRead(SW);

  if (xVal < 200) {
    currentMode = "TRANSLATE";
    updateModeDisplay();
    lastMove = millis();
  } else if (xVal > 800) {
    currentMode = "TRAIN";
    updateModeDisplay();
    lastMove = millis();
  } else if (yVal < 200) {
    currentMode = "PROFILE";
    updateModeDisplay();
    lastMove = millis();
  } else if (yVal > 800) {
    currentMode = "EMERGENCY";
    updateModeDisplay();
    beepConfirm();
    ledMode = 2; // slow blink = alert
    Serial.println("MODE,EMERGENCY");
    lastMove = millis();
  }

  if (swVal == LOW) {
    // center press = confirm/select
    beepConfirm();
    Serial.print("MODE,");
    Serial.println(currentMode);
    lastMove = millis();
  }
}

void updateModeDisplay() {
  lcd.setCursor(0, 0);
  lcd.print("Mode: ");
  lcd.print(currentMode);
  lcd.print("        "); // clear trailing chars
}

// ---------- Accelerometer handling ----------
void handleAccelerometer() {
  if (millis() - lastAccelSample < accelInterval) return;
  lastAccelSample = millis();

  readMPU6050(ax, ay, az);

  Serial.print("ACC,");
  Serial.print(ax);
  Serial.print(",");
  Serial.print(ay);
  Serial.print(",");
  Serial.println(az);
}

void initMPU6050() {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x6B); // power management register
  Wire.write(0);    // wake up MPU6050
  Wire.endTransmission(true);
}

void readMPU6050(int16_t &x, int16_t &y, int16_t &z) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B); // starting register for accel data
  Wire.endTransmission(false);
  Wire.requestFrom(MPU_ADDR, 6, true);

  if (Wire.available() >= 6) {
    x = Wire.read() << 8 | Wire.read();
    y = Wire.read() << 8 | Wire.read();
    z = Wire.read() << 8 | Wire.read();
  }
}

// ---------- RFID handling ----------
void handleRFID() {
  if (!rfid.PICC_IsNewCardPresent() || !rfid.PICC_ReadCardSerial()) return;

  Serial.print("RFID,");
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) Serial.print("0");
    Serial.print(rfid.uid.uidByte[i], HEX);
  }
  Serial.println();

  rfid.PICC_HaltA();
  beepConfirm();
  ledMode = 1; // fast blink briefly to show activity
}

// ---------- Serial messages FROM laptop ----------
void handleIncomingSerial() {
  if (!Serial.available()) return;

  String msg = Serial.readStringUntil('\n');
  msg.trim();
  ledMode = 1; // processing

  if (msg.startsWith("GESTURE,")) {
    String text = msg.substring(8);
    lcd.setCursor(0, 1);
    lcd.print("                ");
    lcd.setCursor(0, 1);
    lcd.print(text);
    beepConfirm();
  } else if (msg.startsWith("STT,")) {
    String text = msg.substring(4);
    lcd.setCursor(0, 1);
    lcd.print("                ");
    lcd.setCursor(0, 1);
    lcd.print(text);
  }

  ledMode = 0; // back to ready
}

// ---------- Buzzer ----------
void beepConfirm() {
  digitalWrite(BUZZER, HIGH);
  delay(80);
  digitalWrite(BUZZER, LOW);
}

// ---------- Status LED patterns ----------
void updateStatusLED() {
  switch (ledMode) {
    case 0: // ready = solid ON
      digitalWrite(STATUS_LED, HIGH);
      break;
    case 1: // processing = fast blink
      if (millis() - lastLedToggle > 150) {
        ledState = !ledState;
        digitalWrite(STATUS_LED, ledState);
        lastLedToggle = millis();
      }
      break;
    case 2: // error/alert = slow blink
      if (millis() - lastLedToggle > 600) {
        ledState = !ledState;
        digitalWrite(STATUS_LED, ledState);
        lastLedToggle = millis();
      }
      break;
    case 3: // off
      digitalWrite(STATUS_LED, LOW);
      break;
  }
}
