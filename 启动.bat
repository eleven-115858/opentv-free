@echo off
chcp 65001 >nul
cd /d "%~dp0"
where node >nul 2>nul || (echo 没装 Node.js，请先到 https://nodejs.org 下载安装。 & pause & exit /b 1)
where ffmpeg >nul 2>nul || echo 提醒：没装 FFmpeg，合成视频会失败。安装命令：winget install Gyan.FFmpeg
if not exist node_modules\vite (
  echo 第一次使用，正在下载组件，请等一会儿……
  call npm install --no-audit --no-fund || (echo 下载失败，请检查网络后再双击一次。 & pause & exit /b 1)
)
if not exist web\dist\index.html (
  echo 正在编译……
  call npm run build || (echo 编译失败。 & pause & exit /b 1)
)
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 60;$i++){try{Invoke-WebRequest -UseBasicParsing http://127.0.0.1:41730 -TimeoutSec 2 ^| Out-Null; Start-Process http://127.0.0.1:41730; break}catch{Start-Sleep 1}}"
echo 地址：http://127.0.0.1:41730 ，用的时候别关这个窗口。
call npm start
pause
