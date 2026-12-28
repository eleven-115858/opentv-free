@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not defined OPENTV_PORT set OPENTV_PORT=41730
rem 免费版用自己的设置文件，不动官方桌面版加密保存的密钥
if not defined OPENTV_CONFIG_PATH set "OPENTV_CONFIG_PATH=%USERPROFILE%\.opentv\free\config.json"
set "PATH=%~dp0runtime\node;%~dp0runtime\ffmpeg;%PATH%"
set OPENTV_SKIP_YTDLP_DOWNLOAD=1
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0extras\windows\prepare.ps1" || (pause & exit /b 1)
if not exist node_modules\.package-lock.json (
  echo 第一次使用，正在下载组件，要几分钟，请别关窗口……
  call npm install --no-audit --no-fund --fetch-retries=5 --registry=https://registry.npmmirror.com || (echo 断了，再试一次…… & call npm install --no-audit --no-fund --fetch-retries=5 --registry=https://registry.npmmirror.com) || (echo 又断了，换官方地址重试…… & call npm install --no-audit --no-fund --fetch-retries=5) || (echo 下载失败，请检查网络后再双击一次。 & pause & exit /b 1)
)
if not exist web\dist\index.html (
  echo 正在编译……
  call npm run build || (echo 编译失败。 & pause & exit /b 1)
)
if not defined OPENTV_NO_OPEN start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 60;$i++){try{$null=Invoke-WebRequest -UseBasicParsing http://127.0.0.1:%OPENTV_PORT% -TimeoutSec 2; Start-Process http://127.0.0.1:%OPENTV_PORT%; break}catch{Start-Sleep 1}}"
echo 地址：http://127.0.0.1:%OPENTV_PORT% ，用的时候别关这个窗口。
call npm start
pause
