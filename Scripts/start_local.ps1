[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$frontendRoot = Join-Path $projectRoot 'frontend'
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
$nodeModules = Join-Path $frontendRoot 'node_modules'
$backendReady = $false
$frontendReady = $false

if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) {
    throw "Backend virtual environment Python was not found: $pythonExe"
}
if (-not (Test-Path -LiteralPath $nodeModules -PathType Container)) {
    throw "Frontend dependencies were not found: $nodeModules"
}

function Test-BackendReady {
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 3
        return $health.status -eq 'healthy'
    } catch {
        return $false
    }
}

function Test-FrontendReady {
    try {
        $null = Invoke-WebRequest -Uri 'http://localhost:3000' -TimeoutSec 3 -UseBasicParsing
        return $true
    } catch {
        return $false
    }
}

function Test-PortListening([int]$port) {
    return @(
        Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    ).Count -gt 0
}

if (Test-BackendReady) {
    $backendReady = $true
    Write-Host 'Backend is already running and healthy.' -ForegroundColor Green
} elseif (Test-PortListening 8000) {
    throw 'Port 8000 is occupied by a service that is not a healthy ResearchAI backend. Close that service and run ResearchAI.bat again.'
} else {
    $backendCommand = "Set-Location -LiteralPath '$projectRoot'; & '$pythonExe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level info"
    Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoExit', '-Command', $backendCommand) -WorkingDirectory $projectRoot
    Write-Host 'Starting FastAPI backend.' -ForegroundColor Green
}

if (Test-FrontendReady) {
    $frontendReady = $true
    Write-Host 'Frontend is already running.' -ForegroundColor Green
} elseif (Test-PortListening 3000) {
    throw 'Port 3000 is occupied by a service that is not the ResearchAI frontend. Close that service and run ResearchAI.bat again.'
} else {
    $frontendCommand = "Set-Location -LiteralPath '$frontendRoot'; npm run dev"
    Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoExit', '-Command', $frontendCommand) -WorkingDirectory $frontendRoot
    Write-Host 'Starting Next.js frontend.' -ForegroundColor Green
}

$deadline = (Get-Date).AddSeconds(120)
while ((Get-Date) -lt $deadline -and -not ($backendReady -and $frontendReady)) {
    if (-not $backendReady) { $backendReady = Test-BackendReady }
    if (-not $frontendReady) { $frontendReady = Test-FrontendReady }
    if (-not ($backendReady -and $frontendReady)) { Start-Sleep -Seconds 2 }
}

if (-not $backendReady -or -not $frontendReady) {
    throw "ResearchAI startup timed out. Backend healthy: $backendReady; frontend ready: $frontendReady. Check the service windows for errors."
}

Write-Host 'ResearchAI is ready.' -ForegroundColor Green
Write-Host 'Backend: http://127.0.0.1:8000'
Write-Host 'Frontend: http://localhost:3000'
