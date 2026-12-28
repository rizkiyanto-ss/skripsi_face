# Database akses_perpustakaan

## Isi folder
- `schema.sql`: membuat database, lima tabel, indeks, relasi foreign key, dan tiga view.
- `seed.sql`: memasukkan data dummy untuk pengujian awal.

## Cara import melalui phpMyAdmin
1. Jalankan Apache dan MySQL dari XAMPP.
2. Buka phpMyAdmin.
3. Pilih menu Import.
4. Import `schema.sql` terlebih dahulu.
5. Setelah berhasil, import `seed.sql`.

Kedua file juga dapat dijalankan melalui command line MySQL/MariaDB.

## Catatan keamanan
- `seed.sql` hanya berisi data dummy.
- Tabel `data_wajah` dibuat tetapi tidak diisi encoding biometrik.
- Tidak ada data pengguna asli, riwayat kunjungan asli, atau log asli.
- Akun admin tidak dibuat otomatis. Buat akun melalui mekanisme aplikasi (`setup_admin.py`) agar password disimpan dengan hash yang sesuai.
- Jangan memasukkan dump database produksi atau data biometrik ke repository publik.
