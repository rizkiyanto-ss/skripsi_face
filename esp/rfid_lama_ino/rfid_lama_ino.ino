#include <WiFi.h>
#include <HTTPClient.h>
#include <ESP32Servo.h>
#include <SPI.h>
#include <MFRC522.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <WiFiManager.h>

// ================= KONFIGURASI API =================
WiFiManagerParameter param_server("server", "Server URL", "http://192.168.100.15:5000", 64);
String serverIP = "http://192.168.100.15:5000";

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

#include <string.h>

// ==========================================
// PEMBACA NDEF MIFARE CLASSIC 1K
// ==========================================
MFRC522::MIFARE_Key ndefKey;

bool bacaBlokMifare(byte alamat, byte *hasil) {
  MFRC522::StatusCode status;
  byte buffer[18];
  byte ukuran = sizeof(buffer);

  byte sektor = alamat / 4;
  byte trailer = sektor * 4 + 3;

  if (alamat == trailer) {
    return false;
  }

  status = rfid.PCD_Authenticate(
    MFRC522::PICC_CMD_MF_AUTH_KEY_A,
    trailer,
    &ndefKey,
    &(rfid.uid)
  );

  if (status != MFRC522::STATUS_OK) {
    Serial.print("[NDEF] Autentikasi gagal blok ");
    Serial.println(alamat);
    return false;
  }

  status = rfid.MIFARE_Read(alamat, buffer, &ukuran);

  if (status != MFRC522::STATUS_OK) {
    Serial.print("[NDEF] Gagal membaca blok ");
    Serial.println(alamat);
    return false;
  }

  memcpy(hasil, buffer, 16);
  return true;
}

bool bacaNDEF(String &nim, String &nama, String &prodi) {
  const byte daftarBlok[] = { 4, 5, 6, 8, 9, 10 };
  byte data[96];
  int posisi = 0;

  for (byte i = 0; i < sizeof(daftarBlok); i++) {
    byte blok[16];
    if (!bacaBlokMifare(daftarBlok[i], blok)) {
      return false;
    }
    memcpy(data + posisi, blok, 16);
    posisi += 16;
  }

  int awalNdef = -1;
  int panjangNdef = 0;

  for (int i = 0; i < posisi - 2; i++) {
    if (data[i] == 0x03) {
      awalNdef = i + 2;
      panjangNdef = data[i + 1];
      break;
    }
  }

  if (awalNdef < 0 || panjangNdef <= 0 || awalNdef + panjangNdef > posisi) {
    Serial.println("[NDEF] TLV tidak ditemukan atau tidak valid.");
    return false;
  }

  int p = awalNdef;

  if (data[p] != 0xD1) {
    Serial.println("[NDEF] Tipe record tidak sesuai.");
    return false;
  }

  byte panjangType = data[p + 1];
  byte panjangPayload = data[p + 2];
  p += 3;

  if (panjangType != 1 || data[p] != 'T') {
    Serial.println("[NDEF] Bukan Text Record.");
    return false;
  }
  p++;

  if (p + panjangPayload > awalNdef + panjangNdef) {
    Serial.println("[NDEF] Panjang payload tidak valid.");
    return false;
  }

  byte statusText = data[p];
  byte panjangBahasa = statusText & 0x3F;
  p++;
  p += panjangBahasa;

  int panjangTeks = panjangPayload - 1 - panjangBahasa;
  if (panjangTeks <= 0) return false;

  String teks = "";
  for (int i = 0; i < panjangTeks; i++) {
    teks += (char)data[p + i];
  }

  Serial.println("[NDEF] Isi kartu:");
  Serial.println(teks);

  teks.replace("\r", "");

  int awalNIM = teks.indexOf("NIM");
  int awalNama = teks.indexOf("Nama");
  int awalProdi = teks.indexOf("Prodi");

  if (awalNIM < 0 || awalNama < 0 || awalProdi < 0) {
    Serial.println("[NDEF] Format identitas tidak lengkap.");
    return false;
  }

  int titikNIM = teks.indexOf(":", awalNIM);
  int titikNama = teks.indexOf(":", awalNama);
  int titikProdi = teks.indexOf(":", awalProdi);

  if (titikNIM < 0 || titikNama < 0 || titikProdi < 0) return false;

  nim = teks.substring(titikNIM + 1, awalNama);
  nama = teks.substring(titikNama + 1, awalProdi);
  prodi = teks.substring(titikProdi + 1);

  nim.trim();
  nama.trim();
  prodi.trim();

  if (nim.length() == 0 || nama.length() == 0 || prodi.length() == 0) {
    return false;
  }

  Serial.println("[NDEF] Identitas berhasil dibaca.");
  Serial.println("NIM: " + nim);
  Serial.println("Nama: " + nama);
  Serial.println("Prodi: " + prodi);

  return true;
}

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
  byte keyNDEF[6] = {
    0xD3, 0xF7, 0xD3, 0xF7, 0xD3, 0xF7
  };
  for (byte i = 0; i < 6; i++) {
    ndefKey.keyByte[i] = keyNDEF[i];
  }
  delay(100);
  
  byte versiRC522 = rfid.PCD_ReadRegister(MFRC522::VersionReg);
  Serial.print("[CEK] Versi RC522: 0x");
  Serial.println(versiRC522, HEX);
  
  if (versiRC522 == 0x00 || versiRC522 == 0xFF) {
    Serial.println("[ERROR] RC522 TIDAK TERDETEKSI! Cek kabel VCC (3.3V), GND, dan SPI!");
  } else {
    Serial.println("[OK] RC522 Terdeteksi dengan baik.");
  }

  // ================= WIFI MANAGER =================
  WiFiManager wm;
  wm.addParameter(&param_server);

  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Cek WiFi...");

  Serial.println("Menghubungkan WiFi via WiFiManager...");
  // wm.resetSettings() tetap dipertahankan sesuai permintaan
  wm.resetSettings();
  bool res = wm.autoConnect("ESP32-Setup", "12345678");

  if (!res) {
    Serial.println("[WARN] Gagal terhubung ke WiFi / portal timeout.");
    lcd.clear();
    lcd.setCursor(0, 0);
    lcd.print("WiFi Gagal");
    lcd.setCursor(0, 1);
    lcd.print("Cek Serial");
    delay(3000);
    ESP.restart();
  } else {
    Serial.print("[OK] WiFi terhubung, IP ESP32: ");
    Serial.println(WiFi.localIP());

    serverIP = String(param_server.getValue());
    if (serverIP.length() == 0) {
      serverIP = "http://192.168.137.1:5000";
    }
    Serial.print("[OK] Server URL: ");
    Serial.println(serverIP);
  }

  delay(1500);
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Sistem Siap");
  lcd.setCursor(0, 1);
  lcd.print("Tempel Kartu...");
}

// ================= FUNGSI BACA RFID (ONLINE) =================
void cekKartuRFID() {
  // Bersihkan state sebelumnya agar kartu dari HALT bisa dibangunkan
  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();

  // Gunakan WakeupA (WUPA) untuk mendeteksi kartu, termasuk yang sedang HALT
  byte bufferATQA[2];
  byte bufferSize = sizeof(bufferATQA);
  MFRC522::StatusCode wakeStatus = rfid.PICC_WakeupA(bufferATQA, &bufferSize);

  if (wakeStatus != MFRC522::STATUS_OK && wakeStatus != MFRC522::STATUS_COLLISION) {
    return; // tidak ada kartu
  }

  Serial.println("[RFID] Ada kartu terdeteksi, membaca...");

  if (!rfid.PICC_ReadCardSerial()) {
    Serial.println("[RFID] Gagal baca serial kartu.");
    rfid.PICC_HaltA();
    rfid.PCD_StopCrypto1();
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

  // Baca isi kartu NDEF (NIM, Nama, Prodi)
  String nim = "";
  String nama = "";
  String prodi = "";
  bool ndefOk = bacaNDEF(nim, nama, prodi);

  if (ndefOk) {
    Serial.println("[RFID] Data kartu lengkap: NIM=" + nim + ", Nama=" + nama + ", Prodi=" + prodi);
  } else {
    Serial.println("[RFID] Data NDEF tidak terbaca, lanjut kirim UID saja.");
  }

  if (WiFi.status() != WL_CONNECTED) {
    tolakAkses("WiFi Terputus");
    rfid.PICC_HaltA(); rfid.PCD_StopCrypto1(); return;
  }

  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Memverifikasi..");

  HTTPClient http;
  http.begin(serverIP + "/api/rfid");
  http.addHeader("Content-Type", "application/json");

  String jsonPayload = "{\"uid\":\"" + uidString + "\"";
  if (ndefOk) {
    jsonPayload += ",\"nim\":\"" + nim + "\",\"nama\":\"" + nama + "\",\"prodi\":\"" + prodi + "\"";
  }
  jsonPayload += "}";

  int httpResponseCode = http.POST(jsonPayload);

  if (httpResponseCode > 0) {
    String response = http.getString();
    Serial.print("[SERVER] Respon: ");
    Serial.println(response);

    bool izin = false;
    String namaResp = "";
    String alasan = "";

    if (response.indexOf("\"izin\": true") >= 0 || response.indexOf("\"izin\":true") >= 0) {
      izin = true;
      
      int namaIndex = response.indexOf("\"nama\":");
      if (namaIndex >= 0) {
        int startQuote = response.indexOf("\"", namaIndex + 7);
        int endQuote = response.indexOf("\"", startQuote + 1);
        if (startQuote >= 0 && endQuote >= 0) {
          namaResp = response.substring(startQuote + 1, endQuote);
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
      Serial.println("[RFID] Akses Diterima: " + namaResp);
      if (!palangTerbuka) {
        bukaPalang(namaResp, "Kartu");
      } else {
        waktuBuka = millis();
        lcd.clear();
        lcd.setCursor(0, 0);
        lcd.print("Halo,");
        lcd.setCursor(0, 1);
        lcd.print(namaResp);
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
      http.begin(serverIP + "/api/perintah");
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