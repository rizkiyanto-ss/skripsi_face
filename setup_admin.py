
import getpass
from werkzeug.security import generate_password_hash
import db

print("=== PEMBUATAN AKUN ADMIN ===")

username = input("Masukkan username admin: ").strip()
password = getpass.getpass("Masukkan password admin: ")

if not username or not password:
    print("Username dan password tidak boleh kosong.")
    raise SystemExit

conn = db.koneksi()
cur = conn.cursor()

try:
    password_hash = generate_password_hash(password)

    cur.execute(
        """
        INSERT INTO admin_users (username, password_hash)
        VALUES (%s, %s)
        """,
        (username, password_hash)
    )

    conn.commit()
    print("Akun administrator berhasil dibuat!")

except Exception as e:
    conn.rollback()
    print("Gagal membuat akun:", e)

finally:
    cur.close()
    conn.close()
