@echo off
cd /d "%~dp0"
call venv\Scripts\activate

tasklist /FI "IMAGENAME eq mysqld.exe" 2>NUL | find /I "mysqld.exe" >NUL
if errorlevel 1 (
    echo MySQL belum jalan. Buka XAMPP, klik Start di MySQL.
    pause
    exit /b
)

python daftar_wajah.py
pause