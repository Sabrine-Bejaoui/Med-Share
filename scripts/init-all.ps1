# Installation et initialisation completes de MedShare (a lancer une fois, puis apres chaque mise a jour).
# Usage : depuis la racine du projet ->  .\scripts\init-all.ps1
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Fichier .env cree : renseignez MEDSHARE_ADMIN_PASSWORD, JWT_SECRET et INTERNAL_API_KEY." -ForegroundColor Yellow }

Write-Host "`n[1/5] Infrastructure Docker (Cassandra, RabbitMQ)" -ForegroundColor Cyan
docker compose up -d
& "$PSScriptRoot\check-infra.ps1"; if ($LASTEXITCODE -ne 0) { throw "Infrastructure indisponible." }

Write-Host "`n[2/5] Environnement Python" -ForegroundColor Cyan
if (-not (Test-Path .venv)) { python -m venv .venv }
$py = Join-Path $root ".venv\Scripts\python.exe"
& $py -m pip install --quiet --upgrade pip
foreach ($svc in "auth-service", "medication-service", "equipment-service", "request-service", "audit-service", "notification-service") {
    Push-Location "services\$svc"; & $py -m pip install --quiet -r requirements.txt; Pop-Location
}

Write-Host "`n[3/5] Tests unitaires" -ForegroundColor Cyan
$apps = @{ "auth-service" = "accounts"; "medication-service" = "medications"; "equipment-service" = "equipment";
           "request-service" = "donation_requests"; "audit-service" = "history"; "notification-service" = "notifications" }
foreach ($svc in $apps.Keys) {
    Push-Location "services\$svc"; & $py manage.py test $apps[$svc] -v 0; $code = $LASTEXITCODE; Pop-Location
    if ($code -ne 0) { throw "Tests en echec : $svc" }
}

Write-Host "`n[4/5] Tables Cassandra et compte administrateur" -ForegroundColor Cyan
foreach ($svc in $apps.Keys) { Push-Location "services\$svc"; & $py manage.py init_cassandra; Pop-Location }
Push-Location services\auth-service; & $py manage.py create_admin; Pop-Location

Write-Host "`n[5/5] Frontend React" -ForegroundColor Cyan
Push-Location frontend; npm install --no-fund --no-audit; Pop-Location

Write-Host "`nInitialisation terminee. Lancez : .\scripts\start-all.ps1" -ForegroundColor Green
