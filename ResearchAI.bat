@echo off
setlocal
set "PROJECT_ROOT=D:\Evidence-Grounded-Research-Assistant"
set "START_SCRIPT=%PROJECT_ROOT%\Scripts\start_local.ps1"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%START_SCRIPT%"
if errorlevel 1 (
    echo.
    echo ResearchAI could not start. Check the message above and the service windows.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$deadline=(Get-Date).AddSeconds(90); $backend=$false; $frontend=$false; while ((Get-Date) -lt $deadline -and -not ($backend -and $frontend)) { try { $null=Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2; $backend=$true } catch {}; try { $null=Invoke-WebRequest 'http://localhost:3000' -TimeoutSec 2; $frontend=$true } catch {}; Start-Sleep -Seconds 2 }; if ($backend -and $frontend) { Start-Process 'http://localhost:3000'; exit 0 } else { Write-Host ('Startup timeout. Backend ready: ' + $backend + '; frontend ready: ' + $frontend); exit 1 }"
if errorlevel 1 (
    echo ResearchAI did not become ready within 90 seconds. Service logs remain open in their windows.
    pause
    exit /b 1
)
endlocal
