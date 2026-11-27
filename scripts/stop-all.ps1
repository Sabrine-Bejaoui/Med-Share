# Arrete les services MedShare demarres par start-all.ps1 (l'infrastructure Docker reste active).
param([switch]$Quiet)
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$pidFile = Join-Path $root "logs\pids.json"
if (Test-Path $pidFile) {
    $pids = Get-Content $pidFile -Raw | ConvertFrom-Json
    foreach ($prop in $pids.PSObject.Properties) {
        # /T : arrete aussi les processus enfants (node lance par npm)
        & taskkill.exe /PID $prop.Value /T /F 2>$null | Out-Null
        if (-not $Quiet) { Write-Host "Arrete : $($prop.Name)" }
    }
    Remove-Item $pidFile
}
# Filet de securite : processus encore a l'ecoute sur les ports MedShare
foreach ($port in (8001..8006 + 5173)) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object { & taskkill.exe /PID $_.OwningProcess /T /F 2>$null | Out-Null }
}
if (-not $Quiet) { Write-Host "Services arretes." }
