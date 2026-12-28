# 缺 Node 或 FFmpeg 时，下载到本文件夹的 runtime\，不改系统设置。
# 版本固定，下载后核对校验码；先用国内镜像，不行再用官方地址。
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$run = Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'runtime'
$nodeVer = 'v24.15.0'
$ffm = 'https://registry.npmmirror.com/-/binary/ffmpeg-static/b6.1.1'
$ffg = 'https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1'

function Get-Checked($name, $urls, $sha, $out) {
  foreach ($u in $urls) {
    Write-Host "正在下载 $name ……"
    & curl.exe -L --fail --retry 3 --connect-timeout 15 --speed-limit 5000 --speed-time 30 -# -o $out $u
    if ($LASTEXITCODE -eq 0 -and (Get-FileHash $out -Algorithm SHA256).Hash -eq $sha) { return }
    Write-Host '没下好，换个地址再试。'
    Remove-Item -LiteralPath $out -ErrorAction SilentlyContinue
  }
  throw "$name 下载失败，请检查网络后再双击一次。"
}

function Test-Node {
  $n = Get-Command node -ErrorAction SilentlyContinue
  if (-not $n) { return $false }
  try { return [version]((& $n.Source -v).TrimStart('v')) -ge [version]'22.19.0' } catch { return $false }
}

function Expand-Gz($from, $to) {
  $i = [IO.File]::OpenRead($from); $o = [IO.File]::Create("$to.part")
  try { $g = New-Object IO.Compression.GZipStream($i, [IO.Compression.CompressionMode]::Decompress); $g.CopyTo($o); $g.Dispose() }
  finally { $o.Dispose(); $i.Dispose() }
  Move-Item -LiteralPath "$to.part" -Destination $to -Force
}

try {
  if (-not [Environment]::Is64BitOperatingSystem) { throw '只支持 64 位 Windows。' }
  New-Item -ItemType Directory -Force $run | Out-Null
  if (-not (Test-Path -LiteralPath "$run\node\node.exe") -and -not (Test-Node)) {
    $zip = "$run\node.zip"; $dir = "node-$nodeVer-win-x64"
    Get-Checked 'Node.js' @("https://registry.npmmirror.com/-/binary/node/$nodeVer/$dir.zip", "https://nodejs.org/dist/$nodeVer/$dir.zip") 'cc5149eabd53779ce1e7bdc5401643622d0c7e6800ade18928a767e940bb0e62' $zip
    Write-Host '正在解压 Node.js ……'
    if (Test-Path -LiteralPath "$run\$dir") { Remove-Item -LiteralPath "$run\$dir" -Recurse -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, $run)
    Rename-Item -LiteralPath "$run\$dir" -NewName 'node'
    Remove-Item -LiteralPath $zip
  }
  $have = (Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue)
  if (-not $have) {
    New-Item -ItemType Directory -Force "$run\ffmpeg" | Out-Null
    foreach ($f in @(@('ffmpeg', '8883a3dffbd0a16cf4ef95206ea05283f78908dbfb118f73c83f4951dcc06d77'), @('ffprobe', 'f309e6223ad89d2fe54bccd420a7709b66fd27540674e92309578ed491a43c8d'))) {
      $exe = "$run\ffmpeg\$($f[0]).exe"
      if (Test-Path -LiteralPath $exe) { continue }
      $gz = "$run\$($f[0]).gz"
      Get-Checked $f[0] @("$ffm/$($f[0])-win32-x64.gz", "$ffg/$($f[0])-win32-x64.gz") $f[1] $gz
      Expand-Gz $gz $exe
      Remove-Item -LiteralPath $gz
    }
  }
  exit 0
} catch {
  Write-Host $_.Exception.Message
  exit 1
}
