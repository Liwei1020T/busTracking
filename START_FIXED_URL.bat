@echo off
REM ============================================
REM 固定 URL 启动脚本
REM ============================================
REM 
REM 首次使用请按以下步骤操作：
REM 
REM 1. 打开 PowerShell，运行：
REM    cloudflared tunnel login
REM    (会打开浏览器，登录 Cloudflare 账号)
REM
REM 2. 创建隧道：
REM    cloudflared tunnel create bus-tracking
REM    (记下显示的 Tunnel ID)
REM
REM 3. 如果你有域名，配置 DNS：
REM    cloudflared tunnel route dns bus-tracking bus.你的域名.com
REM
REM 4. 创建配置文件 C:\Users\你的用户名\.cloudflared\config.yml
REM    内容见 cloudflared-config-example.yml
REM
REM 5. 之后每次只需运行此脚本即可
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
echo Your fixed URL: https://bus.你的域名.com
echo Admin: https://bus.你的域名.com/static/admin.html
echo.

cloudflared tunnel run bus-tracking

pause
