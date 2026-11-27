# Point d'entree unique de MedShare (mode conteneurs, recommande).
#   .\scripts\medshare.ps1 start    construit et lance tout, attend que tout soit pret, ouvre le navigateur
#   .\scripts\medshare.ps1 stop     arrete l'application (donnees conservees)
#   .\scripts\medshare.ps1 status   etat des conteneurs et de la passerelle
#   .\scripts\medshare.ps1 test     tests de bout en bout a travers la passerelle
#   .\scripts\medshare.ps1 logs     derniers journaux de tous les services
param([ValidateSet("start", "stop", "status", "test", "logs")][string]$Action = "start")

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root
$url = "http://localhost:8080"

function Test-Gateway {
    try { return (Invoke-WebRequest "$url/api/auth/health/" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 } catch { return $false }
}

switch ($Action) {
    "start" {
        docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Docker Desktop n'est pas demarre." }
        if (-not (Test-Path .env)) { throw "Fichier .env absent : copiez .env.example en .env et completez-le." }
        # Le mode developpement occupe d'autres ports ; on l'arrete pour eviter toute confusion.
        & "$PSScriptRoot\stop-all.ps1" -Quiet
        docker compose --profile app up -d --build
        Write-Host "`nAttente de la passerelle et des services..." -NoNewline
        $deadline = (Get-Date).AddMinutes(4)
        while (-not (Test-Gateway)) {
            if ((Get-Date) -gt $deadline) { Write-Host ""; docker compose --profile app ps; throw "MedShare n'a pas demarre a temps (voir : .\scripts\medshare.ps1 logs)." }
            Write-Host "." -NoNewline; Start-Sleep 3
        }
        Write-Host "`n`nMedShare est pret : $url" -ForegroundColor Green
        Start-Process $url
    }
    "stop" { docker compose --profile app down; Write-Host "MedShare arrete (les donnees sont conservees)." }
    "status" {
        docker compose --profile app ps --format "table {{.Service}}\t{{.Status}}"
        if (Test-Gateway) { Write-Host "`nPasserelle OK : $url" -ForegroundColor Green } else { Write-Host "`nPasserelle injoignable sur $url" -ForegroundColor Red }
    }
    "test" {
        $g = "$url/api"
        & "$PSScriptRoot\test-auth.ps1" -BaseUrl "$g/auth"
        & "$PSScriptRoot\test-medications.ps1" -Auth "$g/auth" -Med "$g/medications"
        & "$PSScriptRoot\test-flows.ps1" -Auth "$g/auth" -Med "$g/medications" -Eq "$g/equipment" -Req "$g/requests" -Hist "$g/history"
        & "$PSScriptRoot\test-features.ps1" -Base $g
        & "$PSScriptRoot\test-workflow.ps1" -Base $g
    }
    "logs" { docker compose --profile app logs --tail 40 }
}
