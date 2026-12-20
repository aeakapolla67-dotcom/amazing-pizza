<#
.SYNOPSIS
    Publish Amazing Pizza through Cloudflare Tunnel.

.DESCRIPTION
    quick (default):
        Starts the Docker stack and a temporary HTTPS URL on trycloudflare.com.
        No Cloudflare account or domain is required. The URL lives while this PC,
        Docker Desktop and cloudflared stay running.

    named:
        Uses a named Cloudflare Tunnel for amezing.com + www.amezing.com.
        Requires cloudflared login in a browser and the domain to be active in
        the same Cloudflare account (nameservers changed at the registrar).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\publish-public.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\publish-public.ps1 -Mode named

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\publish-public.ps1 -SkipBuild
#>
[CmdletBinding()]
param(
    [ValidateSet('quick', 'named')]
    [string]$Mode = 'quick',
    [string]$TunnelName = 'amazing-pizza',
    [string[]]$Hostnames = @('amezing.com', 'www.amezing.com'),
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Write-Step([string]$Message) {
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Get-Cloudflared {
    $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    $candidates = @()
    if ($cmd) { $candidates += $cmd.Source }
    $candidates += (Join-Path $env:USERPROFILE 'cloudflared\cloudflared.exe')
    $candidates += (Join-Path $ProjectRoot 'cloudflared.exe')
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) {
            return $candidate
        }
    }
    throw 'cloudflared not found. Install it with: winget install --id Cloudflare.cloudflared  (or download from https://github.com/cloudflare/cloudflared/releases) and run this script again.'
}

function Test-Docker {
    $oldPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $null = & docker version --format '{{.Server.Version}}' 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $oldPreference
    }
}

function Ensure-Docker {
    if (Test-Docker) { return }
    $desktop = 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
    if (Test-Path -LiteralPath $desktop) {
        Write-Step 'Starting Docker Desktop...'
        Start-Process -FilePath $desktop
        for ($i = 0; $i -lt 60; $i++) {
            Start-Sleep -Seconds 3
            if (Test-Docker) { return }
        }
    }
    throw 'Docker engine is not ready. Start Docker Desktop, wait until it is running, then try again.'
}

function Add-EnvListValue {
    param(
        [string]$Content,
        [string]$Key,
        [string]$Value
    )
    $pattern = '(?m)^' + [regex]::Escape($Key) + '=([^\r\n]*)$'
    $match = [regex]::Match($Content, $pattern)
    if (-not $match.Success) {
        if ($Content.Length -gt 0 -and -not $Content.EndsWith("`n")) { $Content += "`n" }
        return @{ Content = $Content + $Key + '=' + $Value + "`n"; Changed = $true }
    }
    $items = @($match.Groups[1].Value -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($items -contains $Value) {
        return @{ Content = $Content; Changed = $false }
    }
    $newLine = $Key + '=' + (($items + $Value) -join ',')
    $newContent = $Content.Substring(0, $match.Index) + $newLine + $Content.Substring($match.Index + $match.Length)
    return @{ Content = $newContent; Changed = $true }
}

function Ensure-EnvFile {
    $envPath = Join-Path $ProjectRoot '.env'
    if (-not (Test-Path -LiteralPath $envPath)) {
        throw '.env not found. Copy .env.example to .env, fill in the required values, then run this script again.'
    }
    $content = [System.IO.File]::ReadAllText($envPath)
    $content = $content -replace "`r`n", "`n"
    $changed = $false

    if ($Mode -eq 'quick') {
        $result = Add-EnvListValue -Content $content -Key 'DJANGO_ALLOWED_HOSTS' -Value '.trycloudflare.com'
        $content = $result.Content; if ($result.Changed) { $changed = $true }
        $result = Add-EnvListValue -Content $content -Key 'CSRF_TRUSTED_ORIGINS' -Value 'https://*.trycloudflare.com'
        $content = $result.Content; if ($result.Changed) { $changed = $true }
    } else {
        foreach ($hostname in $Hostnames) {
            $result = Add-EnvListValue -Content $content -Key 'DJANGO_ALLOWED_HOSTS' -Value $hostname
            $content = $result.Content; if ($result.Changed) { $changed = $true }
            $result = Add-EnvListValue -Content $content -Key 'CSRF_TRUSTED_ORIGINS' -Value ("https://" + $hostname)
            $content = $result.Content; if ($result.Changed) { $changed = $true }
        }
    }

    if ($changed) {
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($envPath, $content, $utf8NoBom)
        Write-Step 'Updated .env with the public hostnames needed for this tunnel.'
    }
}

function Start-Stack {
    Ensure-Docker
    Write-Step 'Starting the Docker stack (web + nginx + PostgreSQL + OCR)...'
    if ($SkipBuild) {
        & docker compose up -d
    } else {
        & docker compose up -d --build
    }
    if ($LASTEXITCODE -ne 0) {
        throw 'docker compose up failed. Check the output above.'
    }
}

function Wait-Url {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 45
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 8 -ErrorAction Stop
            if ($response.StatusCode -eq 200) { return $true }
        } catch {
            # keep retrying until the deadline
        }
        Start-Sleep -Milliseconds 1500
    } while ((Get-Date) -lt $deadline)
    return $false
}

function Wait-PublicHealth {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 90
    )
    # Quick-tunnel DNS can take a little while to appear, and querying the
    # hostname too early can be cached as NXDOMAIN by the local resolver.
    # Resolve through 1.1.1.1 and ask curl to connect to that IP with the
    # correct SNI/Host header, so the check is reliable immediately.
    $uri = [System.Uri]$Url
    $hostName = $uri.Host
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $ip = $null
        try {
            $dns = Resolve-DnsName -Name $hostName -Type A -Server 1.1.1.1 -ErrorAction Stop
            $aRecord = $dns | Where-Object { $_.Type -eq 'A' } | Select-Object -First 1
            if ($aRecord) { $ip = $aRecord.IPAddress }
        } catch {
            $ip = $null
        }
        if ($ip) {
            $oldPreference = $ErrorActionPreference
            $ErrorActionPreference = 'Continue'
            try {
                $code = & curl.exe -s -o NUL -w '%{http_code}' --max-time 10 --resolve "$($hostName):443:$ip" $Url 2>$null
            } finally {
                $ErrorActionPreference = $oldPreference
            }
            if ($code -eq '200') { return $true }
        }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)
    return $false
}

if (-not (Test-Path -LiteralPath (Join-Path $ProjectRoot 'docker-compose.yml'))) {
    throw 'docker-compose.yml not found. Run this script from the project folder.'
}

Ensure-EnvFile
Start-Stack

Write-Step 'Waiting for the local site to become healthy...'
if (-not (Wait-Url -Url 'http://127.0.0.1:8000/healthz/' -TimeoutSeconds 60)) {
    throw 'Local health check failed (http://127.0.0.1:8000/healthz/). Run: docker compose logs web'
}

$cloudflared = Get-Cloudflared

if ($Mode -eq 'quick') {
    $logDir = Join-Path $ProjectRoot 'logs'
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    $pidFile = Join-Path $logDir 'cloudflared-quick.pid'
    $logFile = Join-Path $logDir 'cloudflared-quick.log'

    if (Test-Path -LiteralPath $pidFile) {
        $oldPid = (Get-Content -LiteralPath $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
        if ($oldPid -match '^\d+$') {
            Stop-Process -Id ([int]$oldPid) -Force -ErrorAction SilentlyContinue
        }
    }
    if (Test-Path -LiteralPath $logFile) {
        Remove-Item -LiteralPath $logFile -Force -ErrorAction SilentlyContinue
    }

    Write-Step 'Opening Cloudflare quick tunnel...'
    $process = Start-Process -FilePath $cloudflared `
        -ArgumentList @('tunnel', '--url', 'http://127.0.0.1:8000', '--logfile', $logFile, '--loglevel', 'info') `
        -WindowStyle Hidden -PassThru
    Set-Content -LiteralPath $pidFile -Value $process.Id -Encoding ascii

    $publicUrl = $null
    for ($i = 0; $i -lt 50; $i++) {
        Start-Sleep -Milliseconds 800
        if (Test-Path -LiteralPath $logFile) {
            $found = Select-String -LiteralPath $logFile -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' -AllMatches | Select-Object -First 1
            if ($found) {
                $publicUrl = $found.Matches[0].Value
                break
            }
        }
        if ($process.HasExited) {
            throw "cloudflared exited early. See log: $logFile"
        }
    }
    if (-not $publicUrl) {
        throw "Could not read the quick tunnel URL. See log: $logFile"
    }

    Write-Step 'Checking the public HTTPS URL...'
    if (-not (Wait-PublicHealth -Url ($publicUrl + '/healthz/') -TimeoutSeconds 90)) {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        throw "Tunnel URL did not become healthy: $publicUrl (see $logFile)"
    }

    Write-Host ''
    Write-Host 'Amazing Pizza public preview is LIVE:' -ForegroundColor Green
    Write-Host "  $publicUrl" -ForegroundColor Green
    Write-Host "  $publicUrl/healthz/  -> 200 OK"
    Write-Host ''
    Write-Host "Keep this PC awake and Docker Desktop running. Quick tunnel PID: $($process.Id)"
    Write-Host "Stop the tunnel:  Stop-Process -Id $($process.Id)"
    Write-Host 'For the real domain (amezing.com), run:  powershell -ExecutionPolicy Bypass -File scripts\publish-public.ps1 -Mode named'
    exit 0
}

# Named tunnel for the real domain.
$certPath = Join-Path $env:USERPROFILE '.cloudflared\cert.pem'
if (-not (Test-Path -LiteralPath $certPath)) {
    Write-Step 'Cloudflare login is required (a browser window will open)...'
    & $cloudflared tunnel login
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $certPath)) {
        throw 'cloudflared tunnel login did not complete.'
    }
}

Write-Step 'Looking for tunnel...'
$rawTunnels = & $cloudflared tunnel list --output json 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Could not list Cloudflare tunnels.' }
$tunnels = @()
if ($rawTunnels) {
    $parsed = $rawTunnels | ConvertFrom-Json
    if ($parsed) { $tunnels = @($parsed) }
}
$tunnel = $tunnels | Where-Object { $_.name -eq $TunnelName } | Select-Object -First 1

if (-not $tunnel) {
    Write-Step "Creating tunnel '$TunnelName'..."
    & $cloudflared tunnel create $TunnelName | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Could not create tunnel '$TunnelName'." }
    $rawTunnels = & $cloudflared tunnel list --output json 2>$null
    $parsed = $rawTunnels | ConvertFrom-Json
    if ($parsed) { $tunnels = @($parsed) }
    $tunnel = $tunnels | Where-Object { $_.name -eq $TunnelName } | Select-Object -First 1
}
if (-not $tunnel) { throw "Tunnel '$TunnelName' was not found after create." }

$tunnelId = $tunnel.id
$credPath = Join-Path $env:USERPROFILE ".cloudflared\$tunnelId.json"
if (-not (Test-Path -LiteralPath $credPath)) {
    throw "Tunnel credentials missing: $credPath"
}

$cfgDir = Join-Path $env:USERPROFILE '.cloudflared'
$cfgPath = Join-Path $cfgDir 'config.yml'
$credForYaml = $credPath -replace '\\', '/'
$ingressLines = @()
foreach ($hostname in $Hostnames) {
    $ingressLines += "  - hostname: $hostname"
    $ingressLines += '    service: http://127.0.0.1:8000'
}
$configYaml = @(
    "tunnel: $tunnelId"
    "credentials-file: $credForYaml"
    ''
    'ingress:'
) + $ingressLines + @(
    '  - service: http_status:404'
    ''
) -join "`n"
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($cfgPath, $configYaml, $utf8NoBom)

Write-Step ('Routing DNS for: ' + ($Hostnames -join ', '))
foreach ($hostname in $Hostnames) {
    & $cloudflared tunnel route dns --overwrite-dns $TunnelName $hostname | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create DNS route for $hostname. Make sure the domain is added to this Cloudflare account and its nameservers are Active."
    }
}

Write-Host ''
Write-Host 'Tunnel is running. Press Ctrl+C to stop.' -ForegroundColor Green
Write-Host ('Test: https://' + $Hostnames[0] + '/healthz/') -ForegroundColor Green
& $cloudflared tunnel --config $cfgPath run
