@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist h3-bridge\server.py (
  git clone --depth 1 https://github.com/eleven-115858/h3-bridge.git h3-bridge || (echo 下载 h3-bridge 失败，请检查网络和 Git。 & pause & exit /b 1)
)
echo 用的时候别关这个窗口。
py -3 -X utf8 -u gpu_adapter.py
pause
