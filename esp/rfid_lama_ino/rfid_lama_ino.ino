#include <WiFi.h>
#include <HTTPClient.h>
#include <ESP32Servo.h>
#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// ================= KONFIGURASI WIFI & API =================
const char* ssid = "DEMO_LAPTOP";           
const char* password = "12345678";       
const char* serverIP = "http://192.168.137.1:5000"; // GANTI DENGAN IP LAPTOP SERVER

// ================= PIN =================
#define SERVO_PIN   13
#define BUZZER_PIN  27
#define SS_PIN      5
#define RST_PIN     4

// ================= INISIALISASI KOMPONEN =================
Servo palang;
MFRC522 rfid(SS_PIN, RST_PIN);
LiquidCrystal_I2C lcd(0x27, 16, 2); 

const int POSISI_TUTUP = 0;
const int POSISI_BUKA  = 90;
const unsigned long TAHAN_TERBUKA = 2000; 

bool palangTerbuka = false;
unsigned long waktuBuka = 0;
unsigned long waktuCekServer = 0;
unsigned long lastRfidTime = 0;

// ================= FUNGSI AKSI =================
void bunyiValid() {
  tone(BUZZER_PIN, 1000); delay(100);
  noTone(BUZZER_PIN);     delay(50);
  tone(BUZZER_PIN, 1000); delay(100);
  noTone(BUZZER_PIN);
}

void bunyiDitolak() {
  tone(BUZZER_PIN, 500);
  delay(600);
  noTone(BUZZER_PIN);
}

void bukaPalang(String nama = "", String sumber = "") {
  Serial.println("[SERVO] Membuka palang via " + sumber);
  bunyiValid();
  palang.write(POSISI_BUKA);
  palangTerbuka = true;
  waktuBuka = millis();

  lcd.clear();
  if(nama != "" && nama != "null") {
    lcd.setCursor(0, 0);
    lcd.print("Halo,");
    lcd.setCursor(0, 1);
    lcd.print(nama);
  } else {
    lcd.setCursor(0, 0);
    lcd.print("Akses Diterima");
    lcd.setCursor(0, 1);
    lcd.print("Via " + sumber);
  }
}

void tolakAkses(String alasan) {
  Serial.println("[AKSES] Ditolak: " + alasan);
  bunyiDitolak();
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Akses Ditolak!");
  lcd.setCursor(0, 1);
  lcd.print(alasan);
  delay(2000); 
}

// ================= SETUP =================
void setup() {
  Serial.begin(115200);
  delay(1000);

  pinMode(BUZZER_PIN, OUTPUT);
  noTone(BUZZER_PIN);

  palang.setPeriodHertz(50);
  palang.attach(SERVO_PIN, 500, 2400);
  palang.write(POSISI_TUTUP);

  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("Menyambung WiFi");

  SPI.begin(); 
  rfid.PCD_Init();
  delay(100);
  
  byte versiRC522 = rfid.PCD_ReadRegister(MFRC522::VersionReg);
  Serial.print("[CEK] Versi RC522: 0x");
  Serial.println(versiRC522, HEX);
  
  if (versiRC522 == 0x00 || versiRC522 == 0xFF) {
    Serial.println("[ERROR] RC522 TIDAK TERDETEKSI! Cek kabel VCC (3.3V), GND, dan SPI!");
  } else {
    Serial.println("[OK] RC522 Terdeteksi dengan baik.");
  }

  Serial.print("Menghubungkan WiFi");
  WiFi.begin(ssid, password);
  
  int timeout = 0;
  while (WiFi.status() != WL_CONNECTED && timeout < 20) { 
    delay(500); Serial.print("."); timeout++;
  }
  
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[OK] WiFi terhubung, IP ESP32: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("[WARN] Gagal konek WiFi. Sistem tidak bisa verifikasi.");
  }

  // ==============================
  delay(1500);
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Sistem Siap");
  lcd.setCursor(0, 1);
  lcd.print("Tempel Kartu...");
}

// ================= FUNGSI BACA RFID (ONLINE) =================
void cekKartuRFID() {
  if (!rfid.PICC_IsNewCardPresent()) {
    return; 
  }
  
  Serial.println("[RFID] Ada kartu terdeteksi, membaca...");

  if (!rfid.PICC_ReadCardSerial()) {
    Serial.println("[RFID] Gagal baca serial kartu.");
    return;
  }

  String uidString = "";
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) uidString += "0";
    uidString += String(rfid.uid.uidByte[i], HEX);
  }
  uidString.toUpperCase();
  
  Serial.print("[RFID] UID: ");
  Serial.println(uidString);

  if (millis() - lastRfidTime < 2000) {
    rfid.PICC_HaltA(); rfid.PCD_StopCrypto1(); return;
  }
  lastRfidTime = millis();

  if (WiFi.status() != WL_CONNECTED) {
    tolakAkses("WiFi Terputus");
    rfid.PICC_HaltA(); rfid.PCD_StopCrypto1(); return;
  }

  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Memverifikasi..");

  HTTPClient http;
  http.begin(String(serverIP) + "/api/rfid");
  http.addHeader("Content-Type", "application/json");

  String jsonPayload = "{\"uid\":\"" + uidString + "\"}";
  int httpResponseCode = http.POST(jsonPayload);

  if (httpResponseCode > 0) {
    String response = http.getString();
    Serial.print("[SERVER] Respon: ");
    Serial.println(response);

    bool izin = false;
    String nama = "";
    String alasan = "";

    if (response.indexOf("\"izin\": true") >= 0 || response.indexOf("\"izin\":true") >= 0) {
      izin = true;
      
      int namaIndex = response.indexOf("\"nama\":");
      if (namaIndex >= 0) {
        int startQuote = response.indexOf("\"", namaIndex + 7);
        int endQuote = response.indexOf("\"", startQuote + 1);
        if (startQuote >= 0 && endQuote >= 0) {
          nama = response.substring(startQuote + 1, endQuote);
        }
      }
    } else {
      int alasanIndex = response.indexOf("\"alasan\":");
      if (alasanIndex >= 0) {
        int startQuote = response.indexOf("\"", alasanIndex + 9);
        int endQuote = response.indexOf("\"", startQuote + 1);
        if (startQuote >= 0 && endQuote >= 0) {
          alasan = response.substring(startQuote + 1, endQuote);
        }
      }
    }

    if (izin) {
      Serial.println("[RFID] Akses Diterima: " + nama);
      if (!palangTerbuka) {
        bukaPalang(nama, "Kartu");
      } else {
        waktuBuka = millis();
        // Tampilkan nama lagi jika kartu ditempel saat palang terbuka
        lcd.clear();
        lcd.setCursor(0, 0);
        lcd.print("Halo,");
        lcd.setCursor(0, 1);
        lcd.print(nama);
      }
    } else {
      if (alasan == "") alasan = "Kartu Asing";
      tolakAkses(alasan);
    }
  } else {
    Serial.print("[ERROR] Gagal request HTTP: ");
    Serial.println(httpResponseCode);
    tolakAkses("Server Error");
  }

  http.end();
  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();
}

// ================= FUNGSI CEK PERINTAH (WAJAH) =================
void cekPerintahServer() {
  if (millis() - waktuCekServer >= 1000) { 
    waktuCekServer = millis();
    
    if (WiFi.status() == WL_CONNECTED) {
      HTTPClient http;
      http.begin(String(serverIP) + "/api/perintah");
      int kode = http.GET();
      
      if (kode == 200) {
        String balasan = http.getString();
        
        if (balasan.indexOf("\"buka\": true") >= 0 || balasan.indexOf("\"buka\":true") >= 0) {
          if (!palangTerbuka) {
            bukaPalang("", "Wajah");
          } else {
            waktuBuka = millis(); 
          }
        }
        
        else if (balasan.indexOf("\"ditolak\": true") >= 0 || balasan.indexOf("\"ditolak\":true") >= 0) {
          tolakAkses("Wajah Asing");
        }
      }
      http.end();
    }
  }
}

// ================= LOOP =================
void loop() {
  if (palangTerbuka && millis() - waktuBuka >= TAHAN_TERBUKA) {
    Serial.println("[SERVO] Menutup palang");
    palang.write(POSISI_TUTUP);
    palangTerbuka = false;
    
    lcd.clear();
    lcd.setCursor(0, 0);
    lcd.print("Sistem Siap");
    lcd.setCursor(0, 1);
    lcd.print("Tempel Kartu...");
  }

  cekKartuRFID();
  cekPerintahServer();
}