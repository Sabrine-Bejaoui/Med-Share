# Demarre tous les services MedShare en arriere-plan (journaux dans logs\).
# Usage : depuis la racine du projet ->  .\scripts\start-all.ps1     (arret : .\scripts\stop-all.ps1)
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
New-Item -ItemType Directory -Force logs | Out-Null

& "$PSScriptRoot\stop-all.ps1" -Quiet
docker compose up -d | Out-Null

$processes = @(
    @{ Name = "auth-service";       Dir = "services\auth-service";       Args = "manage.py runserver 127.0.0.1:8001 --noreload" },
    @{ Name = "medication-service"; Dir = "services\medication-service"; Args = "manage.py runserver 127.0.0.1:8002 --noreload" },
    @{ Name = "equipment-service";  Dir = "services\equipment-service";  Args = "manage.py runserver 127.0.0.1:8003 --noreload" },
    @{ Name = "request-service";    Dir = "services\request-service";    Args = "manage.py runserver 127.0.0.1:8004 --noreload" },
    @{ Name = "audit-service";      Dir = "services\audit-service";      Args = "manage.py runserver 127.0.0.1:8005 --noreload" },
    @{ Name = "audit-consumer";     Dir = "services\audit-service";      Args = "manage.py consume_events" },
    @{ Name = "notification-service"; Dir = "services\notification-service"; Args = "manage.py runserver 127.0.0.1:8006 --noreload" },
    @{ Name = "notification-consumer"; Dir = "services\notification-service"; Args = "manage.py consume_events" }
)

$pids = @{}
foreach ($p in $processes) {
    $proc = Start-Process -FilePath $py -ArgumentList $p.Args -WorkingDirectory (Join-Path $root $p.Dir) `
        -RedirectStandardOutput "logs\$($p.Name).out.log" -RedirectStandardError "logs\$($p.Name).log" `
        -WindowStyle Hidden -PassThru
    $pids[$p.Name] = $proc.Id
    Write-Host "Demarre : $($p.Name) (PID $($proc.Id))"
}

$ports = @(8001..8006)
if (Test-Path "frontend\package.json") {
    $npm = (Get-Command npm.cmd).Source
    $front = Start-Process -FilePath $npm -ArgumentList "run dev" -WorkingDirectory (Join-Path $root "frontend") `
        -RedirectStandardOutput "logs\frontend.out.log" -RedirectStandardError "logs\frontend.log" -WindowStyle Hidden -PassThru
    $pids["frontend"] = $front.Id
    $ports += 5173
    Write-Host "Demarre : frontend (PID $($front.Id))"
}
$pids | ConvertTo-Json | Set-Content logs\pids.json -Encoding utf8

Write-Host "`nAttente des services..."
$deadline = (Get-Date).AddSeconds(60)
foreach ($port in $ports) {
    # Vite ecoute sur "localhost" (souvent ::1), les services Django sur 127.0.0.1
    $hostName = if ($port -eq 5173) { "localhost" } else { "127.0.0.1" }
    while (-not (Test-NetConnection $hostName -Port $port -WarningAction SilentlyContinue -InformationLevel Quiet)) {
        if ((Get-Date) -gt $deadline) { Write-Host "[ECHEC] port $port (voir logs\)" -ForegroundColor Red; break }
        Start-Sleep -Milliseconds 500
    }
}
Write-Host "`nMedShare : http://localhost:5173" -ForegroundColor Green
