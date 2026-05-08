$ErrorActionPreference = "Stop"

$projectRoot = "d:\gitwork\CI-Auto-Insight-Engine"
$qmdPath = Join-Path $projectRoot "자동차구매전환_발표자료_ko.qmd"
$localQuartoDir = Join-Path $env:LOCALAPPDATA "quarto"

# Quarto on Windows expects cmd.exe to be discoverable.
if (-not ($env:PATH -split ';' | Where-Object { $_ -eq 'C:\Windows\System32' })) {
    $env:PATH = "C:\Windows\System32;$env:PATH"
}

# Ensure the standard Quarto cache/config directory exists for the current user.
if (-not (Test-Path $localQuartoDir)) {
    New-Item -ItemType Directory -Path $localQuartoDir -Force | Out-Null
}

Write-Host "Using PATH:" $env:PATH
Write-Host "Using Quarto local dir:" $localQuartoDir
Write-Host "Previewing:" $qmdPath

Set-Location $projectRoot
quarto preview $qmdPath
