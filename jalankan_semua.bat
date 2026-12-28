@echo off
cd /d "%~dp0"
call venv\Scripts\activate

echo Memeriksa MySQL...
tasklist /FI "IMAGENAME eq mysqld.exe" 2>NUL | find /I "mysqld.exe" >NUL
if errorlevel 1 (
    echo MySQL belum jalan. Buka XAMPP, klik Start di MySQL, lalu jalankan ulang file ini.
    pause
    exit /b
)
echo MySQL OK.

echo.
echo Menjalankan API...
start "API" cmd /k python api.py
timeout /t 3 >nul

echo Menjalankan pengenalan wajah...
start "Kenali Wajah" cmd /k python kenali_wajah.py

echo.
echo Dua jendela sudah terbuka: API dan Kenali Wajah.
echo Tutup jendela masing-masing untuk menghentikan sistem.
timeout /t 3 >nul