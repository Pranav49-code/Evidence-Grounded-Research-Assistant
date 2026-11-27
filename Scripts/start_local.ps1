[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$frontendRoot = Join-Path $projectRoot 'frontend'
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
$nodeModules = Join-Path $frontendRoot 'node_modules'

if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) {
    throw "Backend virtual environment Python was not found: $pythonExe"
}
if (-not (Test-Path -LiteralPath $nodeModules -PathType Container)) {
    throw "Frontend dependencies were not found: $nodeModules"
}

$occupied = @()
foreach ($port in @(8000, 3000)) {
    $connections = @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
    foreach ($connection in $connections) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($connection.OwningProcess)" -ErrorAction SilentlyContinue
        $occupied += [pscustomobject]@{
            Port        = $port
            ProcessId   = $connection.OwningProcess
            Name        = if ($process) { $process.Name } else { 'Unavailable' }
            CommandLine = if ($process) { $process.CommandLine } else { 'Unavailable' }
        }
    }
}

if ($occupied.Count -gt 0) {
    Write-Host 'A required development port is already occupied. No services were started.' -ForegroundColor Yellow
    $occupied | Format-List Port, ProcessId, Name, CommandLine
    exit 1
}

$backendCommand = "Set-Location -LiteralPath '$projectRoot'; & '$pythonExe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level info"
$frontendCommand = "Set-Location -LiteralPath '$frontendRoot'; npm run dev"

Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoExit', '-Command', $backendCommand) -WorkingDirectory $projectRoot
Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoExit', '-Command', $frontendCommand) -WorkingDirectory $frontendRoot

Write-Host 'Started FastAPI and Next.js in separate PowerShell windows.' -ForegroundColor Green
Write-Host 'FastAPI: http://127.0.0.1:8000'
Write-Host 'Next.js: http://localhost:3000'
