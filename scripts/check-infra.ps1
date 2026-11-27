# Vérifie que l'infrastructure MedShare (étape 1) fonctionne.
# Usage : depuis la racine du projet ->  .\scripts\check-infra.ps1

$ok = $true

function Test-Step($label, [scriptblock]$check) {
    try {
        $result = & $check
        if ($result) { Write-Host "[OK]    $label" -ForegroundColor Green }
        else { Write-Host "[ECHEC] $label" -ForegroundColor Red; $script:ok = $false }
    } catch {
        Write-Host "[ECHEC] $label : $($_.Exception.Message)" -ForegroundColor Red
        $script:ok = $false
    }
}

Test-Step "Cassandra est healthy" {
    (docker inspect -f "{{.State.Health.Status}}" medshare-cassandra) -eq "healthy"
}

Test-Step "Les 5 keyspaces MedShare existent" {
    $ks = docker exec medshare-cassandra cqlsh -e "DESCRIBE KEYSPACES"
    $expected = "medshare_auth","medshare_medications","medshare_equipment","medshare_requests","medshare_audit"
    ($expected | Where-Object { ($ks -join " ") -notmatch $_ }).Count -eq 0
}

Test-Step "RabbitMQ est healthy" {
    (docker inspect -f "{{.State.Health.Status}}" medshare-rabbitmq) -eq "healthy"
}

Test-Step "Port AMQP 5672 ouvert" {
    (Test-NetConnection localhost -Port 5672 -WarningAction SilentlyContinue).TcpTestSucceeded
}

Test-Step "Interface RabbitMQ http://localhost:15672 repond" {
    (Invoke-WebRequest http://localhost:15672 -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200
}

if ($ok) { Write-Host "`nInfrastructure prete." -ForegroundColor Green; exit 0 }
else { Write-Host "`nAu moins une verification a echoue (voir docker compose logs)." -ForegroundColor Red; exit 1 }
