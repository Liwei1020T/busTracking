@echo off
REM ============================================
REM Fixed URL Startup Script
REM ============================================
REM 
REM First-time setup instructions:
REM 
REM 1. Open PowerShell and run:
REM    cloudflared tunnel login
REM    (This will open a browser to login to your Cloudflare account)
REM
REM 2. Create a tunnel:
REM    cloudflared tunnel create bus-tracking
REM    (Note the Tunnel ID that is displayed)
REM
REM 3. If you have a domain, configure DNS:
REM    cloudflared tunnel route dns bus-tracking bus.your-domain.com
REM
REM 4. Create config file at C:\Users\YourUsername\.cloudflared\config.yml
REM    See cloudflared-config-example.yml for contents
REM
REM 5. After setup, just run this script each time
REM ============================================

echo.
echo ========================================
echo   Bus Headcount - Fixed URL Tunnel
echo ========================================
echo.

cd /d "%~dp0"

echo [1] Starting local server...
start "FastAPI Server" cmd /k "C:\Users\tanli\Desktop\Jabil\QR_tracking\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000"

timeout /t 3 /nobreak > nul

echo [2] Starting Cloudflare Tunnel...
echo.
echo Your fixed URL: https://bus.your-domain.com
echo Admin: https://bus.your-domain.com/static/admin.html
echo.

cloudflared tunnel run bus-tracking

pause
