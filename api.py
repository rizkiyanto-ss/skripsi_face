import threading
import time
import base64
import io
import numpy as np
import face_recognition
from datetime import datetime, timedelta
from PIL import Image
from flask import Flask, jsonify, request, render_template_string, session, redirect
from werkzeug.security import check_password_hash
from functools import wraps
import os
import db
from uniface.detection import RetinaFace
from uniface.spoofing import MiniFASNet

# Inisialisasi model Anti-Spoofing
detector_spoof = RetinaFace()
spoofer = MiniFASNet()

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "SmartLibrary_2026_Admin!X9pL#72mQ"
)

# ==========================================
# SISTEM LOGIN ADMIN
# ==========================================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "admin_id" not in session:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

@app.route("/login", methods=["GET", "POST"])
def login():
    pesan = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = db.koneksi()
        cur = conn.cursor()

        try:
            cur.execute(
                "SELECT id, username, password_hash FROM admin_users WHERE username = %s AND aktif = 1",
                (username,)
            )
            admin = cur.fetchone()

            if admin and check_password_hash(admin[2], password):
                session.clear()
                session["admin_id"] = admin[0]
                session["admin_username"] = admin[1]

                tujuan = request.args.get("next", "/")
                if not tujuan.startswith("/") or tujuan.startswith("//"):
                    tujuan = "/"

                return redirect(tujuan)
            else:
                pesan = "Username atau password salah."

        finally:
            cur.close()
            conn.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Login Admin - Smart Library</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial, sans-serif;
                background: #f4f7f6;
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
                margin: 0;
            }
            .login-box {
                background: white;
                padding: 35px;
                width: 340px;
                border-radius: 12px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.1);
            }
            h2 {
                text-align: center;
                color: #2c3e50;
            }
            input {
                width: 100%;
                padding: 12px;
                margin: 10px 0;
                box-sizing: border-box;
                border: 1px solid #ccc;
                border-radius: 5px;
            }
            button {
                width: 100%;
                padding: 12px;
                background: #3498db;
                color: white;
                border: none;
                border-radius: 5px;
                cursor: pointer;
                font-weight: bold;
            }
            button:hover {
                background: #2980b9;
            }
            .pesan {
                color: red;
                text-align: center;
            }
        </style>
    </head>
    <body>
        <div class="login-box">
            <h2>📚 Smart Library</h2>
            <p style="text-align:center;">Login Administrator</p>

            <form method="POST">
                <input type="text" name="username"
                       placeholder="Username" required>

                <input type="password" name="password"
                       placeholder="Password" required>

                <p class="pesan">{{ pesan }}</p>

                <button type="submit">LOGIN</button>
            </form>
        </div>
    </body>
    </html>
    """, pesan=pesan)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

COOLDOWN_KUNJUNGAN = 10
COOLDOWN_TOLAK = 5
terakhir = {}
perintah = {"buka": False}
kunci = threading.Lock()

# ==========================================
# FUNGSI BANTUAN API
# ==========================================
def boleh_catat(kunci_log, cooldown):
    sekarang = time.time()
    with kunci:
        if sekarang - terakhir.get(kunci_log, 0) >= cooldown:
            terakhir[kunci_log] = sekarang
            return True
    return False

def minta_buka():
    with kunci:
        perintah["buka"] = True

@app.get("/api/ping")
def ping():
    return jsonify(status="ok")

@app.post("/api/wajah")
def wajah():
    d = request.get_json(force=True)
    id_pengguna = int(d["id_pengguna"])
    nama = db.nama_pengguna(id_pengguna)
    if nama is None: return jsonify(izin=False, alasan="Pengguna tidak ditemukan"), 404
    
    # --- CEK APAKAH SUDAH ABSEN HARI INI ---
    db_conn = db.koneksi()
    cur = db_conn.cursor()
    cur.execute("SELECT COUNT(*) FROM kunjungan WHERE id_pengguna = %s AND DATE(waktu) = CURDATE()", (id_pengguna,))
    sudah_absen = cur.fetchone()[0] > 0
    cur.close(); db_conn.close()

    if sudah_absen:
        # Jika sudah absen, tetap kirim perintah buka tapi JANGAN catat lagi
        minta_buka()
        return jsonify(izin=True, nama=nama, dicatat=False, pesan="Akses Diterima (Sudah absen hari ini)")

    # Jika belum absen hari ini, baru catat ke database
    dicatat = boleh_catat(("WAJAH", id_pengguna), COOLDOWN_KUNJUNGAN)
    if dicatat:
        db.catat_kunjungan(id_pengguna, "WAJAH", d.get("tujuan"), d.get("jarak"), d.get("waktu_proses_ms"))
        minta_buka()
    return jsonify(izin=True, nama=nama, dicatat=dicatat)
@app.post("/api/rfid")
def rfid():
    d = request.get_json(force=True)
    uid = str(d["uid"]).strip().upper()
    pengguna = db.cari_pengguna_uid(uid)
    
    if pengguna is None:
        if boleh_catat(("TOLAK", "RFID", uid), COOLDOWN_TOLAK):
            db.catat_ditolak("RFID", "Kartu tidak terdaftar", uid_kartu=uid)
        return jsonify(izin=False, alasan="Kartu tidak terdaftar")
    
    id_pengguna, nama = pengguna
    
    # --- CEK APAKAH SUDAH ABSEN HARI INI ---
    db_conn = db.koneksi()
    cur = db_conn.cursor()
    cur.execute("SELECT COUNT(*) FROM kunjungan WHERE id_pengguna = %s AND DATE(waktu) = CURDATE()", (id_pengguna,))
    sudah_absen = cur.fetchone()[0] > 0
    cur.close(); db_conn.close()

    if sudah_absen:
        minta_buka()
        return jsonify(izin=True, nama=nama, dicatat=False, pesan="Akses Diterima (Sudah absen hari ini)")

    dicatat = boleh_catat(("RFID", id_pengguna), COOLDOWN_KUNJUNGAN)
    if dicatat:
        db.catat_kunjungan(id_pengguna, "RFID", d.get("tujuan"))
        minta_buka()
    return jsonify(izin=True, nama=nama, dicatat=dicatat)

@app.post("/api/ditolak")
def ditolak():
    d = request.get_json(force=True)
    jalur = d.get("jalur", "WAJAH")
    alasan = d.get("alasan", "Tidak dikenal")
    
    # Catat ke database (pakai cooldown agar database tidak penuh)
    dicatat = boleh_catat(("TOLAK", jalur, alasan), COOLDOWN_TOLAK)
    if dicatat: 
        db.catat_ditolak(jalur, alasan, d.get("uid_kartu"), d.get("jarak"))
    
    # SELALU kirim sinyal ke ESP32, meskipun database tidak mencatat (karena cooldown)
    with kunci:
        perintah["ditolak"] = True
        
    return jsonify(izin=False, dicatat=dicatat)

@app.get("/api/perintah")
def ambil_perintah():
    with kunci:
        buka = perintah.get("buka", False)
        ditolak = perintah.get("ditolak", False)
        perintah["buka"] = False
        perintah["ditolak"] = False
    return jsonify(buka=buka, ditolak=ditolak)

@app.post("/api/absen_wajah")
def absen_wajah():
    try:
        data = request.get_json()
        image_b64 = data.get("image")
        if "," in image_b64: image_b64 = image_b64.split(",")[1]
        
        # Konversi base64 ke numpy array (BGR)
        img_bytes = base64.b64decode(image_b64)
        img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
        img_np = np.array(img)
        
        # --- 1. CEK LIVENESS (Anti-Spoofing) ---
        faces = detector_spoof.detect(img_np)
        if len(faces) == 0:
            return jsonify(sukses=False, pesan="Wajah tidak terdeteksi oleh model anti-spoofing.")
        
        face = faces[0]
        result = spoofer.predict(img_np, face.bbox)
        if not result.is_real:
            # Wajah terdeteksi FAKE
            if boleh_catat(("TOLAK", "WAJAH", "Spoofing"), COOLDOWN_TOLAK):
                db.catat_ditolak("WAJAH", "Spoofing Terdeteksi")
            return jsonify(sukses=False, pesan=f"Wajah Palsu Terdeteksi (Fake {result.confidence:.0%})")
        
        # --- 2. JIKA ASLI, LANJUTKAN PENGENALAN ---
        lokasi = face_recognition.face_locations(img_np)
        if len(lokasi) != 1: 
            return jsonify(sukses=False, pesan=f"Wajah tidak jelas. (Terdeteksi {len(lokasi)})")
        
        id_list, nama_list, enc_list = db.ambil_semua_encoding()
        if not enc_list: 
            return jsonify(sukses=False, pesan="Belum ada data wajah.")
        
        enc = face_recognition.face_encodings(img_np, lokasi)[0]
        jarak = face_recognition.face_distance(enc_list, enc)
        idx = int(np.argmin(jarak))
        
        if jarak[idx] < 0.5:
            id_pengguna = id_list[idx]; nama = nama_list[idx]
            
            db_conn = db.koneksi()
            cur = db_conn.cursor()
            cur.execute("SELECT COUNT(*) FROM kunjungan WHERE id_pengguna = %s AND DATE(waktu) = CURDATE()", (id_pengguna,))
            sudah_absen = cur.fetchone()[0] > 0
            cur.close(); db_conn.close()

            if sudah_absen:
                minta_buka()
                return jsonify(sukses=True, nama=nama, pesan="Akses Diterima (Sudah absen hari ini)")
            
            db.catat_kunjungan(id_pengguna, "WAJAH", jarak_wajah=float(jarak[idx]))
            minta_buka()
            return jsonify(sukses=True, nama=nama, pesan="Kunjungan dicatat")
            
        else:
            if boleh_catat(("TOLAK", "WAJAH", "Tidak dikenal"), COOLDOWN_TOLAK):
                db.catat_ditolak("WAJAH", "Tidak dikenal", jarak_wajah=float(jarak[idx]))
            return jsonify(sukses=False, pesan="Wajah tidak dikenali.")
    except Exception as e:
        return jsonify(sukses=False, pesan="Error server: " + str(e))

DATA_PRODI = {
    "Informatika S1": "Fakultas Ilmu Komputer", "Sistem Informasi S1": "Fakultas Ilmu Komputer",
    "Teknologi Informasi S1": "Fakultas Ilmu Komputer", "S2 Ilmu Komputer": "Fakultas Ilmu Komputer",
    "Ilmu Komunikasi S1": "Fakultas Ilmu Sosial", "Bisnis Digital S1": "Fakultas Ekonomi",
    "Manajemen S1": "Fakultas Ekonomi", "Kebidanan D3": "Fakultas Ilmu Kesehatan",
    "Fisioterapi S1": "Fakultas Ilmu Kesehatan", "Kebidanan S1": "Fakultas Ilmu Kesehatan",
    "Hukum S1": "Fakultas Hukum"
}
DAFTAR_FAKULTAS = sorted(list(set(DATA_PRODI.values())))

# ==========================================
# TEMPLATE DASAR (CSS & NAVBAR)
# ==========================================
def buat_halaman(konten_html):
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Sistem Perpustakaan</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, sans-serif; margin: 0; background-color: #f4f7f6; }}
            .navbar {{ background-color: #2c3e50; overflow: hidden; padding: 15px 40px; display: flex; align-items: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
            .navbar h2 {{ color: white; margin: 0; flex: 1; font-size: 20px; }}
            .navbar a {{ float: left; color: #ecf0f1; text-align: center; padding: 10px 20px; text-decoration: none; font-size: 16px; border-radius: 5px; margin-left: 10px; transition: 0.3s; }}
            .navbar a:hover {{ background-color: #3498db; color: white; }}
            .navbar .logout-btn {{
    background-color: #e74c3c;
    color: white !important;
    font-weight: bold;
    margin-left: 20px;
}}

.navbar .logout-btn:hover {{
    background-color: #c0392b;

}}
            .container {{ padding: 30px 40px; max-width: 1200px; margin: auto; }}
            .card {{ background: white; padding: 25px; border-radius: 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.05); margin-bottom: 25px; }}
            table {{ border-collapse: collapse; width: 100%; margin-top: 10px; }}
            th, td {{ border-bottom: 1px solid #ddd; padding: 12px; text-align: left; }}
            th {{ background-color: #34495e; color: white; }}
            .btn {{ padding: 12px 20px; background-color: #2ecc71; color: white; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; display: inline-block; font-weight: bold;}}
            .btn:hover {{ background-color: #27ae60; }}
            .btn-primary {{ background-color: #3498db; }}
            .btn-primary:hover {{ background-color: #2980b9; }}
            .btn-danger {{ background-color: #e74c3c; }}
            .btn-danger:hover {{ background-color: #c0392b; }}
            .form-group {{ margin-bottom: 15px; }}
            .form-group label {{ display: block; margin-bottom: 5px; font-weight: bold; color: #555; }}
            .form-group input, .form-group select {{ width: 100%; padding: 12px; border: 1px solid #ccc; border-radius: 5px; box-sizing: border-box; font-size: 14px; }}
            .hero {{ background: linear-gradient(135deg, #3498db, #8e44ad); color: white; padding: 40px; border-radius: 10px; text-align: center; margin-bottom: 30px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); }}
            .hero h1 {{ margin: 0 0 10px 0; font-size: 32px; }}
            .hero p {{ margin: 0; font-size: 18px; opacity: 0.9; }}
            .menu-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; }}
            .menu-card {{ background: white; padding: 30px; border-radius: 10px; text-align: center; box-shadow: 0 4px 15px rgba(0,0,0,0.05); text-decoration: none; color: #333; transition: 0.3s; border-bottom: 4px solid #3498db; }}
            .menu-card:hover {{ transform: translateY(-5px); box-shadow: 0 8px 20px rgba(0,0,0,0.1); }}
            .menu-card h3 {{ margin: 15px 0 10px 0; color: #2c3e50; }}
            .menu-card p {{ color: #777; margin: 0; }}
            .icon {{ font-size: 40px; }}
            @media print {{ .navbar, .no-print, .btn, form {{ display: none !important; }} body {{ background-color: white; }} .container {{ padding: 0; max-width: 100%; }} .card {{ box-shadow: none; border: 1px solid #ddd; page-break-inside: avoid; }} th {{ background-color: #eee !important; color: black !important; }} }}
        </style>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    </head>
    <body>
        <div class="navbar no-print">
            <h2>📚 Smart Library System</h2>
            <a href="/">Beranda</a>
            <a href="/pendaftaran">Pendaftaran</a>
            <a href="/absensi">Absensi Wajah</a>
            <a href="/monitoring">Monitoring & Laporan</a>
            <a href="/logout" class="logout-btn">Logout</a>
        </div>
        <div class="container">{konten_html}</div>
    </body>
    </html>
    """

# ==========================================
# HALAMAN WEB
# ==========================================
@app.get("/")
@login_required
def beranda():
    konten = """
    <div class="hero"><h1>Selamat Datang di Smart Access Perpustakaan</h1><p>Sistem integrasi RFID dan Face Recognition berbasis IoT</p></div>
    <div class="menu-grid">
        <a href="/pendaftaran" class="menu-card"><div class="icon">👤</div><h3>Pendaftaran</h3><p>Daftarkan identitas dan ambil foto wajah baru.</p></a>
        <a href="/absensi" class="menu-card"><div class="icon">📸</div><h3>Absensi Wajah</h3><p>Lakukan scan wajah untuk mencatat kunjungan.</p></a>
        <a href="/monitoring" class="menu-card"><div class="icon">📊</div><h3>Laporan</h3><p>Lihat rekap kunjungan dan cetak PDF.</p></a>
    </div>
    """
    return buat_halaman(konten)

@app.route("/pendaftaran", methods=["GET", "POST"])
@login_required
def pendaftaran():
    pesan = ""
    if request.method == "POST":
        nim = request.form.get("nim"); nama = request.form.get("nama"); kategori = request.form.get("kategori")
        prodi = request.form.get("prodi"); fakultas = request.form.get("fakultas")
        uid = request.form.get("uid", "").strip().upper()
        image_b64 = request.form.get("image_data")
        
        # Jika UID kosong, pastikan bernilai None
        if uid:
            uid = uid.replace(":", " ").replace("-", " ")
            while "  " in uid: uid = uid.replace("  ", " ")
            uid = uid.strip()
            if uid == "":
                uid = None
        else:
            uid = None
        try:
            id_baru = db.tambah_pengguna(nim, nama, kategori, prodi, fakultas, uid)
            if image_b64:
                if "," in image_b64: image_b64 = image_b64.split(",")[1]
                img_np = np.array(Image.open(io.BytesIO(base64.b64decode(image_b64))).convert('RGB'))
                lokasi = face_recognition.face_locations(img_np)
                if len(lokasi) != 1:
                    pesan = f"<p style='color:orange;'><b>Peringatan:</b> Identitas {nama} tersimpan, gagal daftar wajah.</p>"
                else:
                    db.simpan_encoding(id_baru, face_recognition.face_encodings(img_np, lokasi)[0])
                    pesan = f"<p style='color:green;'><b>Berhasil!</b> Identitas dan Wajah {nama} didaftarkan.</p>"
            else:
                pesan = f"<p style='color:orange;'><b>Berhasil!</b> Identitas {nama} tersimpan, foto belum diambil.</p>"
        except Exception as e:
            pesan = f"<p style='color:red;'><b>Gagal:</b> {e}</p>"
    opsi_fakultas = "".join([f"<option value='{f}'>{f}</option>" for f in DAFTAR_FAKULTAS])
    konten = f"""
    <div class="card" style="max-width: 900px; margin: auto;">
        <h2>Form Pendaftaran Pengguna</h2>{pesan}
        <form method="POST" id="formPendaftaran">
            <div style="display: flex; gap: 30px; flex-wrap: wrap;">
                <div style="flex: 1; min-width: 300px;">
                    <div class="form-group"><label>NIM / NIDN</label><input type="text" name="nim" required placeholder="Masukkan NIM"></div>
                    <div class="form-group"><label>Nama Lengkap</label><input type="text" name="nama" required placeholder="Nama Lengkap"></div>
                    <div class="form-group"><label>Kategori</label><select name="kategori"><option value="mahasiswa">Mahasiswa</option><option value="dosen">Dosen</option><option value="karyawan">Karyawan</option><option value="nonanggota">Non-Anggota</option></select></div>
                    <div class="form-group"><label>Fakultas</label><select name="fakultas" id="fakultas" onchange="updateProdi()" required><option value="">-- Pilih Fakultas --</option>{opsi_fakultas}</select></div>
                    <div class="form-group"><label>Program Studi</label><select name="prodi" id="prodi" required><option value="">-- Pilih Fakultas Dahulu --</option></select></div>
                    <div class="form-group"><label>UID Kartu RFID (Opsional)</label><input type="text" name="uid" placeholder="C3 28 28 38"></div>
                </div>
                <div style="flex: 1; min-width: 300px; text-align: center; background: #f8f9fa; padding: 20px; border-radius: 10px;">
                    <label style="display:block; margin-bottom:15px; font-weight:bold; font-size: 18px;">Ambil Foto Wajah</label>
                    <div style="position: relative; display: inline-block; border: 4px solid #3498db; border-radius: 10px; overflow: hidden;">
                        <video id="video" width="320" height="240" autoplay style="display: block;"></video>
                        <canvas id="canvas" width="320" height="240" style="display:none;"></canvas>
                    </div><br>
                    <button type="button" onclick="ambilFoto()" class="btn btn-primary" style="margin-top: 15px; width: 100%;">📷 Ambil Foto</button>
                    <p id="statusKamera" style="color: #e74c3c; font-size: 14px; margin-top: 15px; font-weight: bold;">Kamera belum diambil</p>
                    <input type="hidden" name="image_data" id="image_data">
                </div>
            </div>
            <hr style="margin: 30px 0; border: 0; border-top: 1px solid #ddd;">
            <button type="submit" class="btn" style="width: 100%; font-size: 18px; padding: 15px;">Simpan Data & Wajah</button>
        </form>
    </div>
    <script>
        const dataProdi = {str({k: v for k, v in DATA_PRODI.items()}).replace("'", '"')};
        const prodiPerFakultas = {{}};
        for (const [prodi, fakultas] of Object.entries(dataProdi)) {{
            if (!prodiPerFakultas[fakultas]) prodiPerFakultas[fakultas] = [];
            prodiPerFakultas[fakultas].push(prodi);
        }}
        function updateProdi() {{
            const fakultas = document.getElementById('fakultas').value;
            const prodiSelect = document.getElementById('prodi');
            prodiSelect.innerHTML = '<option value="">-- Pilih Prodi --</option>';
            if (fakultas && prodiPerFakultas[fakultas]) {{
                prodiPerFakultas[fakultas].forEach(prodi => {{
                    const opt = document.createElement('option'); opt.value = prodi; opt.innerHTML = prodi; prodiSelect.appendChild(opt);
                }});
            }}
        }}
        const video = document.getElementById('video'); const canvas = document.getElementById('canvas');
        const status = document.getElementById('statusKamera'); const inputGambar = document.getElementById('image_data');
        
        navigator.mediaDevices.enumerateDevices().then(devices => {{
            const videoDevices = devices.filter(d => d.kind === 'videoinput');
            let targetCam = videoDevices.find(d => d.label.toLowerCase().includes('integrated') || d.label.toLowerCase().includes('laptop'));
            if (!targetCam) targetCam = videoDevices[1] || videoDevices[0];
            return navigator.mediaDevices.getUserMedia({{ video: {{ deviceId: targetCam.deviceId, width: 320, height: 240 }} }});
        }}).then(stream => {{ video.srcObject = stream; }}).catch(err => {{ status.innerText = "Kamera gagal: " + err; }});

        function ambilFoto() {{
            const context = canvas.getContext('2d'); context.drawImage(video, 0, 0, 320, 240);
            inputGambar.value = canvas.toDataURL('image/jpeg');
            status.innerText = "✅ Foto berhasil diambil! Siap disimpan."; status.style.color = "#27ae60";
        }}
    </script>
    """
    return buat_halaman(konten)

@app.route("/absensi")
@login_required
def absensi():
    konten = """
    <div class="card" style="max-width: 800px; margin: auto; text-align: center;">
        <h2>Absensi Kunjungan via Wajah</h2>
        <p>Hadapkan wajah Anda ke kamera eksternal. Sistem akan mencocokkan wajah dengan database secara otomatis.</p>
        
        <div style="position: relative; display: inline-block; margin: 20px 0;">
            <video id="video" width="480" height="360" autoplay playsinline style="background: #000; border-radius: 10px; border: 4px solid #3498db; object-fit: cover;"></video>
            <canvas id="canvas" width="480" height="360" style="display:none;"></canvas>
        </div>

        <h3 id="statusAbsen" style="color: #7f8c8d; margin-top: 15px;">Menyiapkan kamera...</h3>
        <p style="color: #bdc3c7; font-size: 14px;">Sistem akan otomatis men-scan wajah setiap 3 detik.</p>
    </div>

    <script>
        const video = document.getElementById('video');
        const canvas = document.getElementById('canvas');
        const status = document.getElementById('statusAbsen');
        let isProcessing = false;
        let scanInterval = null;

        function mulaiKamera() {
            status.innerText = "Meminta izin kamera...";
            status.style.color = "#7f8c8d";

            // Memaksa menggunakan kamera eksternal (Webcam USB)
            navigator.mediaDevices.enumerateDevices().then(devices => {
                const videoDevices = devices.filter(d => d.kind === 'videoinput');
                // Cari kamera yang namanya mengandung "USB"
                let targetCam = videoDevices.find(d => d.label.toLowerCase().includes('usb'));
                if (!targetCam) targetCam = videoDevices[0]; // Fallback ke kamera pertama
                return navigator.mediaDevices.getUserMedia({ video: { deviceId: targetCam.deviceId, width: 480, height: 360 } });
            }).then(stream => { 
                video.srcObject = stream; 
                status.innerText = "Kamera siap. Silakan hadapkan wajah.";
                status.style.color = "#27ae60";
                if (scanInterval) clearInterval(scanInterval);
                scanInterval = setInterval(scanWajah, 3000); 
            }).catch(err => { 
                status.innerText = "Gagal membuka kamera: " + err.name + ". Pastikan izin diberikan atau tutup program CMD.";
                status.style.color = "red";
            });
        }

        window.onload = mulaiKamera;

        function scanWajah() {
            if (isProcessing || !video.srcObject) return; 
            isProcessing = true;
            
            const context = canvas.getContext('2d');
            context.drawImage(video, 0, 0, 480, 360);
            const imageData = canvas.toDataURL('image/jpeg');

            fetch('/api/absen_wajah', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ image: imageData })
            })
            .then(response => response.json())
            .then(data => {
                if (data.sukses) {
                    status.innerText = "✅ " + data.nama + " (" + data.pesan + ")";
                    status.style.color = "#27ae60";
                } else {
                    status.innerText = "❌ " + data.pesan;
                    status.style.color = "#e74c3c";
                }
            })
            .catch(err => { console.log("Gagal scan"); })
            .finally(() => { isProcessing = false; });
        }
    </script>
    """
    return buat_halaman(konten)

@app.get("/monitoring")
@login_required
def monitoring():
    tipe = request.args.get("tipe", "hari"); nilai = request.args.get("nilai", ""); f_fakultas = request.args.get("fakultas", "")
    if not nilai:
        if tipe == "hari": nilai = time.strftime("%Y-%m-%d")
        elif tipe == "minggu": nilai = time.strftime("%Y-%m-%d")
        elif tipe == "bulan": nilai = time.strftime("%Y-%m")
        else: nilai = time.strftime("%Y")
    teks_periode = nilai
    if tipe == "minggu":
        try:
            dt = datetime.strptime(nilai, "%Y-%m-%d"); senin = dt - timedelta(days=dt.weekday()); minggu = senin + timedelta(days=6)
            teks_periode = f"Minggu Ke-{dt.isocalendar()[1]} ({senin.strftime('%d %b %Y')} s/d {minggu.strftime('%d %b %Y')})"
        except: pass
    elif tipe == "bulan":
        try:
            dt = datetime.strptime(nilai, "%Y-%m"); teks_periode = dt.strftime("Bulan %B %Y")
        except: pass
    db_conn = db.koneksi(); cur = db_conn.cursor()
    where_clauses = []; params = []
    if tipe == "hari": where_clauses.append("DATE(waktu) = %s"); params.append(nilai)
    elif tipe == "minggu": where_clauses.append("YEARWEEK(waktu, 1) = YEARWEEK(%s, 1)"); params.append(nilai)
    elif tipe == "bulan": where_clauses.append("LEFT(waktu, 7) = %s"); params.append(nilai)
    else: where_clauses.append("LEFT(waktu, 4) = %s"); params.append(nilai)
    if f_fakultas: where_clauses.append("fakultas LIKE %s"); params.append(f"%{f_fakultas}%")
    sql_where = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    cur.execute(f"SELECT waktu, nama_pengguna, nomor_identitas, prodi, fakultas, jalur FROM laporan_kunjungan {sql_where} ORDER BY waktu DESC LIMIT 100", tuple(params))
    data = cur.fetchall()
    cur.execute(f"SELECT jalur, COUNT(*) FROM laporan_kunjungan {sql_where} GROUP BY jalur", tuple(params))
    rekap = cur.fetchall()
    cur.execute(f"SELECT fakultas, COUNT(*) FROM laporan_kunjungan {sql_where} GROUP BY fakultas", tuple(params))
    chart_data = cur.fetchall()
    cur.close(); db_conn.close()

    baris_tabel = ""
    for row in data:
        warna = "green" if row[5] == "WAJAH" else "blue"
        baris_tabel += f"<tr><td>{row[0]}</td><td>{row[1]}</td><td>{row[2]}</td><td>{row[3] or '-'}</td><td>{row[4] or '-'}</td><td><b style='color:{warna};'>{row[5]}</b></td></tr>"
    if not data: baris_tabel = "<tr><td colspan='6' style='text-align:center;'>Tidak ada data.</td></tr>"

    kotak_rekap = ""; total = 0
    for r in rekap:
        total += r[1]
        kotak_rekap += f"<div style='padding:20px; background:#ecf0f1; border-left:5px solid #3498db; border-radius:5px; flex:1; margin-right:15px;'><h4 style='margin:0;color:#7f8c8d;'>Jalur {r[0]}</h4><h2 style='margin:5px 0 0 0;color:#2c3e50;'>{r[1]} Orang</h2></div>"
    if total > 0:
        kotak_rekap += f"<div style='padding:20px; background:#d5f5e3; border-left:5px solid #2ecc71; border-radius:5px; flex:1;'><h4 style='margin:0;color:#27ae60;'>Total</h4><h2 style='margin:5px 0 0 0;color:#145a32;'>{total} Orang</h2></div>"
    else: kotak_rekap = "<p>Tidak ada data.</p>"

    labels_fakultas = [row[0] if row[0] else "Lainnya" for row in chart_data]
    values_fakultas = [row[1] for row in chart_data]
    opsi_fakultas_filter = "<option value=''>Semua Fakultas</option>"
    for f in DAFTAR_FAKULTAS:
        sel = "selected" if f == f_fakultas else ""
        opsi_fakultas_filter += f"<option value='{f}' {sel}>{f}</option>"
    input_tanggal = f'<input type="date" name="nilai" value="{nilai}" style="width:150px;">' if tipe in ["hari", "minggu"] else (f'<input type="month" name="nilai" value="{nilai}" style="width:150px;">' if tipe == "bulan" else f'<input type="number" name="nilai" value="{nilai}" style="width:150px;">')

    konten = f"""
    <div class="card no-print">
        <h2>Filter Laporan</h2>
        <form method="GET" style="display:flex; gap:15px; align-items:flex-end; flex-wrap:wrap;">
            <div class="form-group" style="margin:0;"><label>Tipe Laporan</label><select name="tipe" id="tipeLaporan" onchange="ubahInputTanggal()"><option value="hari" {'selected' if tipe=='hari' else ''}>Harian</option><option value="minggu" {'selected' if tipe=='minggu' else ''}>Mingguan</option><option value="bulan" {'selected' if tipe=='bulan' else ''}>Bulanan</option><option value="tahun" {'selected' if tipe=='tahun' else ''}>Tahunan</option></select></div>
            <div class="form-group" style="margin:0;" id="wadahTanggal"><label>Tanggal/Bulan/Tahun</label>{input_tanggal}</div>
            <div class="form-group" style="margin:0;"><label>Fakultas (Opsional)</label><select name="fakultas">{opsi_fakultas_filter}</select></div>
            <button type="submit" class="btn btn-primary">Tampilkan</button>
            <a href="/monitoring" class="btn" style="background-color:#95a5a6;">Reset</a>
            <button type="button" onclick="window.print()" class="btn btn-danger">🖨️ Export PDF</button>
        </form>
    </div>
    <div style="margin-bottom:20px;"><h3 style="margin:0; color:#2c3e50;">Periode: <span style="color:#3498db;">{teks_periode}</span></h3></div>
    <div style="display:flex; gap:25px; flex-wrap:wrap; margin-bottom:25px;">
        <div class="card" style="flex:1; min-width:300px; margin-bottom:0;"><h3>Ringkasan</h3><div style="display:flex; gap:15px; margin-top:20px;">{kotak_rekap}</div></div>
        <div class="card" style="flex:1; min-width:500px; margin-bottom:0; display:flex; justify-content:space-around; align-items:center; flex-wrap:wrap;">
            <div style="text-align:center; width:250px;"><h4>Grafik Donat</h4><div id="wadahGrafik1" style="display:none; color:#7f8c8d; font-style:italic;">Tidak ada data</div><canvas id="chartFakultas" style="max-height:200px;"></canvas></div>
            <div style="text-align:center; width:250px;"><h4>Grafik Batang</h4><div id="wadahGrafik2" style="display:none; color:#7f8c8d; font-style:italic;">Tidak ada data</div><canvas id="chartBatang" style="max-height:200px;"></canvas></div>
        </div>
    </div>
    <div class="card">
        <h3>Detail Riwayat</h3>
        <table><tr><th>Waktu</th><th>Nama</th><th>NIM</th><th>Prodi</th><th>Fakultas</th><th>Jalur</th></tr>{baris_tabel}</table>
    </div>
    <script>
        const labelsData = {labels_fakultas}; const valuesData = {values_fakultas};
        if (valuesData.length === 0) {{
            document.getElementById('chartFakultas').style.display = 'none'; document.getElementById('chartBatang').style.display = 'none';
            document.getElementById('wadahGrafik1').style.display = 'block'; document.getElementById('wadahGrafik2').style.display = 'block';
        }} else {{
            const warna = ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF', '#FF9F40'];
            new Chart(document.getElementById('chartFakultas').getContext('2d'), {{ type: 'doughnut', data: {{ labels: labelsData, datasets: [{{ data: valuesData, backgroundColor: warna }}] }}, options: {{ plugins: {{ legend: {{ display: false }} }} }} }});
            new Chart(document.getElementById('chartBatang').getContext('2d'), {{ type: 'bar', data: {{ labels: labelsData, datasets: [{{ label: 'Pengunjung', data: valuesData, backgroundColor: '#3498db' }}] }}, options: {{ plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ beginAtZero: true, ticks: {{ stepSize: 1 }} }} }} }} }});
        }}
        function ubahInputTanggal() {{
            const tipe = document.getElementById('tipeLaporan').value; const wadah = document.getElementById('wadahTanggal');
            if (tipe === 'hari' || tipe === 'minggu') {{ wadah.innerHTML = '<label>Pilih Tanggal</label><input type="date" name="nilai" style="width:150px;">'; }}
            else if (tipe === 'bulan') {{ wadah.innerHTML = '<label>Pilih Bulan</label><input type="month" name="nilai" style="width:150px;">'; }}
            else if (tipe === 'tahun') {{ wadah.innerHTML = '<label>Pilih Tahun</label><input type="number" name="nilai" min="2000" max="2100" placeholder="YYYY" style="width:150px;">'; }}
        }}
    </script>
    """
    return buat_halaman(konten)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)