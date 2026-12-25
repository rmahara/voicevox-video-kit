# VOICEVOXの音声エンジンを、このPCの中だけで使えるように起動する。
$Kit = Split-Path -Parent $PSScriptRoot
$PathFile = Join-Path $Kit 'voicevox-path.txt'
$Dir = if (Test-Path -LiteralPath $PathFile) { (Get-Content -LiteralPath $PathFile -Encoding UTF8 -TotalCount 1).Trim() }
       else { Join-Path $Kit 'voicevox' }
$Engine = Join-Path $Dir 'VOICEVOX\vv-engine\run.exe'

if (-not (Test-Path -LiteralPath $Engine)) {
    Write-Host 'VOICEVOX が見つかりません。先に install.bat を実行してください。' -ForegroundColor Red
    exit 1
}
try {
    $running = Invoke-RestMethod 'http://127.0.0.1:50021/version' -TimeoutSec 3
    Write-Host "VOICEVOX はもう起動しています (版 $running)。"
    exit 0
} catch { }

Write-Host 'VOICEVOX を起動します。動画を作っている間は、この画面を閉じないでください。終わるときは Ctrl + C です。'
& $Engine --host 127.0.0.1 --port 50021
