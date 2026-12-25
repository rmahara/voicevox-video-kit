# 動画作成に必要なものをそろえる。何度実行してもよい(入っているものは飛ばす)。
param([string]$VoicevoxDir)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Kit = Split-Path -Parent $PSScriptRoot
$PathFile = Join-Path $Kit 'voicevox-path.txt'
$Version = '0.26.3'
$ZipName = "voicevox-windows-cpu-$Version.zip"
$ZipUrl = "https://github.com/VOICEVOX/voicevox/releases/download/$Version/$ZipName"
$ZipHash = 'e27c78f03fc1492a30f9e667074c969e0437a5404cb832cb660726617e4b1311'
$ZipBytes = 2127668771
$NeedBytes = 5.5GB

function Write-Step($Text) { Write-Host "`n== $Text" -ForegroundColor Cyan }
function Write-Ok($Text) { Write-Host "   OK  $Text" -ForegroundColor Green }

# winget が入れたコマンドを、ターミナルを開き直さずに使えるようにする
function Update-SessionPath {
    $saved = 'Machine', 'User' | ForEach-Object { [Environment]::GetEnvironmentVariable('Path', $_) }
    $env:Path = (@($env:Path) + $saved | Where-Object { $_ }) -join ';'
}

function Install-App($Name, $Id, [scriptblock]$Test) {
    if (& $Test) { Write-Ok "$Name は入っています"; return }
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "winget がありません。Microsoft Store で「アプリ インストーラー」を入れてください。"
    }
    Write-Host "   $Name を入れます"
    & winget install --id $Id --exact --source winget --accept-package-agreements --accept-source-agreements
    Update-SessionPath
    if (-not (& $Test)) {
        throw "$Name を確認できません。PCを再起動して、もう一度 install.bat を実行してください。"
    }
    Write-Ok $Name
}

# Python 3.9以上を探す。Microsoft Storeを開くだけの偽の python.exe は、実行に失敗するので選ばれない
function Find-Python {
    $check = 'import sys; print(sys.executable if sys.version_info >= (3, 9) else str())'
    foreach ($candidate in @(@('py', '-3'), @('python'))) {
        if (-not (Get-Command $candidate[0] -ErrorAction SilentlyContinue)) { continue }
        $options = @($candidate | Select-Object -Skip 1)
        try { $found = & $candidate[0] @options -c $check 2>$null } catch { continue }
        if ($LASTEXITCODE -eq 0 -and $found) { return $found }
    }
}

function Test-Chrome {
    $keys = 'HKLM:', 'HKCU:' | ForEach-Object { "$_\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe" }
    [bool]($keys | Where-Object { Test-Path $_ })
}

function Get-EnginePath($Dir) { Join-Path $Dir 'VOICEVOX\vv-engine\run.exe' }

function Install-Voicevox($Dir) {
    if (Test-Path -LiteralPath (Get-EnginePath $Dir)) { Write-Ok "VOICEVOX は入っています ($Dir)"; return }
    New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    Push-Location -LiteralPath $Dir
    try {
        $done = if (Test-Path $ZipName) { (Get-Item $ZipName).Length } else { 0 }
        $free = (Get-Item .).PSDrive.Free
        if ($null -ne $free -and $free + $done -lt $NeedBytes) {
            throw ("空き容量が足りません。約5.5GB必要ですが、{0:N1}GBしかありません。別のドライブに入れるには、.\install.bat D:\voicevox のように場所を指定してください。" -f ($free / 1GB))
        }
        if ($done -lt $ZipBytes) {
            Write-Host "   約2GBをダウンロードします。途中で止まっても、もう一度実行すれば続きから始まります"
            & curl.exe -L --fail --retry 3 -C - -o $ZipName $ZipUrl
            if ($LASTEXITCODE -ne 0) { throw "ダウンロードに失敗しました。もう一度 install.bat を実行してください。" }
        }
        Write-Host "   ファイルが壊れていないか確認しています"
        if ((Get-FileHash $ZipName -Algorithm SHA256).Hash -ne $ZipHash) {
            throw "ダウンロードしたファイルが正しくありません。$Dir\$ZipName を消して、もう一度実行してください。"
        }
        Write-Host "   展開しています(数分かかることがあります)"
        & "$env:SystemRoot\System32\tar.exe" -xf $ZipName
        if ($LASTEXITCODE -ne 0) { throw "展開に失敗しました。$Dir\VOICEVOX を消して、もう一度実行してください。" }
        Remove-Item $ZipName
    } finally { Pop-Location }
    Write-Ok "VOICEVOX ($Dir)"
}

function Install-Packages {
    $python = Join-Path $Kit '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        & (Find-Python) -m venv (Join-Path $Kit '.venv')
        if ($LASTEXITCODE -ne 0) { throw "Pythonの仮想環境を作れませんでした。" }
    }
    & $python -m pip install -q --disable-pip-version-check -r (Join-Path $Kit 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw "Pythonの部品を入れられませんでした。ネットの接続を確認してください。" }
    Write-Ok 'Playwright'
}

try {
    if (-not $VoicevoxDir) {
        $VoicevoxDir = if (Test-Path -LiteralPath $PathFile) { (Get-Content -LiteralPath $PathFile -Encoding UTF8 -TotalCount 1).Trim() }
                       else { Join-Path $Kit 'voicevox' }
    }
    $VoicevoxDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($VoicevoxDir)

    Write-Step '1/3 必要なソフト'
    Install-App 'Python' 'Python.Python.3.13' { [bool](Find-Python) }
    Install-App 'Google Chrome' 'Google.Chrome' { Test-Chrome }
    Install-App 'ffmpeg' 'Gyan.FFmpeg' { [bool](Get-Command ffmpeg -ErrorAction SilentlyContinue) }

    Write-Step '2/3 VOICEVOX'
    Install-Voicevox $VoicevoxDir
    Set-Content -LiteralPath $PathFile -Value $VoicevoxDir -Encoding UTF8

    Write-Step '3/3 Pythonの部品'
    Install-Packages

    Write-Host "`n準備ができました。" -ForegroundColor Green
    Write-Host '次は start-voicevox.bat を開いてから、docs\claude-guide.html の手順に進んでください。'
} catch {
    Write-Host "`nエラー: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
