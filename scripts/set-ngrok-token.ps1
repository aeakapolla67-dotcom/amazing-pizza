$ErrorActionPreference = 'Stop'

$ngrok = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\ngrok.exe'
if (-not (Test-Path -LiteralPath $ngrok)) {
    $pkg = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages') -Recurse -Filter 'ngrok.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($pkg) { $ngrok = $pkg.FullName }
}
if (-not (Test-Path -LiteralPath $ngrok)) {
    Write-Host 'ngrok.exe was not found. Run: winget install --id Ngrok.Ngrok -e' -ForegroundColor Red
    Read-Host 'Press Enter to close'
    exit 1
}

Write-Host ''
Write-Host 'Paste your ngrok authtoken below and press Enter.' -ForegroundColor Cyan
Write-Host '(Copy it from https://dashboard.ngrok.com/get-started/your-authtoken)' -ForegroundColor DarkGray
Write-Host ''
$token = Read-Host 'Authtoken'
if ([string]::IsNullOrWhiteSpace($token)) {
    Write-Host 'Token is empty - nothing was saved.' -ForegroundColor Red
    Read-Host 'Press Enter to close'
    exit 1
}

& $ngrok config add-authtoken $token.Trim()
if ($LASTEXITCODE -eq 0) {
    Write-Host ''
    Write-Host 'Authtoken saved successfully.' -ForegroundColor Green
    Write-Host 'Next: double-click AmazingPizza-Start-Ngrok.bat on your Desktop.' -ForegroundColor Green
} else {
    Write-Host ''
    Write-Host 'Failed to save authtoken. Check the token and try again.' -ForegroundColor Red
}
Write-Host ''
Read-Host 'Press Enter to close'
