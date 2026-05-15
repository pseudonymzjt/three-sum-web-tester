@echo off
cd /d "%~dp0"
call venv\Scripts\activate
set PYTHONIOENCODING=utf-8

:: 获取本机局域网 IP（取第一个非 127 的 IPv4）
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4" ^| findstr /v "127.0.0.1"') do (
    set LOCAL_IP=%%a
    goto :found_ip
)
:found_ip
echo ========================================
echo  本机地址:   http://127.0.0.1:5000
echo  局域网地址: http://%LOCAL_IP%:5000
echo ========================================
echo.
python app.py --host 0.0.0.0 --port 5000
