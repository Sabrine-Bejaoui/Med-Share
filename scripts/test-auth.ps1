# Test de bout en bout de auth-service (etape 2).
# Prerequis : infrastructure demarree, auth-service lance sur le port 8001,
#             tables creees (init_cassandra) et admin cree (create_admin).
# Usage : depuis la racine du projet ->  .\scripts\test-auth.ps1

param([string]$BaseUrl = "http://127.0.0.1:8001/api/auth")

$ErrorActionPreference = "Stop"
$script:failures = 0

# Lecture du .env (identifiants admin de developpement)
$envFile = Join-Path $PSScriptRoot "..\.env"
$cfg = @{}
Get-Content $envFile | Where-Object { $_ -match '^\s*[^#].*=' } | ForEach-Object {
    $k, $v = $_ -split '=', 2; $cfg[$k.Trim()] = $v.Trim()
}

function Call($Method, $Path, $Body = $null, $Token = $null) {
    $headers = @{}
    if ($Token) { $headers["Authorization"] = "Bearer $Token" }
    $params = @{ Uri = "$BaseUrl$Path"; Method = $Method; Headers = $headers; UseBasicParsing = $true }
    if ($Body) {
        $params.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 5))
        $params.ContentType = "application/json; charset=utf-8"
    }
    try {
        $r = Invoke-WebRequest @params
        $content = if ($r.Content) { [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json } else { $null }
        return @{ Status = [int]$r.StatusCode; Body = $content }
    } catch [System.Net.WebException] {
        $resp = $_.Exception.Response
        if (-not $resp) { throw }
        $reader = New-Object IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)
        $text = $reader.ReadToEnd()
        $content = if ($text) { $text | ConvertFrom-Json } else { $null }
        return @{ Status = [int]$resp.StatusCode; Body = $content }
    }
}

function Expect($label, $actual, $expected) {
    if ($actual -eq $expected) { Write-Host "[OK]    $label" -ForegroundColor Green }
    else { Write-Host "[ECHEC] $label (attendu: $expected, obtenu: $actual)" -ForegroundColor Red; $script:failures++ }
}

function Claims($jwt) {
    $part = $jwt.Split('.')[1].Replace('-', '+').Replace('_', '/')
    switch ($part.Length % 4) { 2 { $part += '==' } 3 { $part += '=' } }
    return [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($part)) | ConvertFrom-Json
}

$run = Get-Random -Maximum 999999
$password = "Test-MedShare-$run"
$member = @{ email = "membre.$run@test.tn"; password = $password; first_name = "Salma"; last_name = "Test";
             governorate = "Sousse"; phone = "+21698123456"; roles = @("DONOR", "BENEFICIARY"); consent = $true }
$pharma = @{ email = "pharma.$run@test.tn"; password = $password; first_name = "Karim"; last_name = "Test";
             governorate = "Tunis"; roles = @("PHARMACIST"); license_number = "PH-$run"; consent = $true }

Write-Host "`n--- Sante et inscription ---"
Expect "GET /health -> 200" (Call GET "/health/").Status 200

$r = Call POST "/register/" $member
Expect "Inscription donateur+beneficiaire -> 201" $r.Status 201
Expect "  statut ACTIVE" $r.Body.user.status "ACTIVE"
Expect "Inscription avec le meme e-mail -> 409" (Call POST "/register/" $member).Status 409

$r = Call POST "/register/" $pharma
Expect "Inscription pharmacien -> 201" $r.Status 201
Expect "  statut PENDING_VERIFICATION" $r.Body.user.status "PENDING_VERIFICATION"
$pharmaId = $r.Body.user.id

$bad = $pharma.Clone(); $bad.email = "mix.$run@test.tn"; $bad.roles = @("PHARMACIST", "DONOR")
Expect "Pharmacien + donateur refuse -> 400" (Call POST "/register/" $bad).Status 400
$bad = $member.Clone(); $bad.email = "adm.$run@test.tn"; $bad.roles = @("ADMIN")
Expect "Auto-inscription ADMIN refusee -> 400" (Call POST "/register/" $bad).Status 400
$bad = $member.Clone(); $bad.email = "noconsent.$run@test.tn"; $bad.consent = $false
Expect "Sans consentement -> 400" (Call POST "/register/" $bad).Status 400

Write-Host "`n--- Connexion et profil ---"
Expect "Mauvais mot de passe -> 401" (Call POST "/login/" @{ email = $member.email; password = "faux-mot-de-passe" }).Status 401
$r = Call POST "/login/" @{ email = $member.email; password = $password }
Expect "Connexion membre -> 200" $r.Status 200
$memberAccess = $r.Body.access; $memberRefresh = $r.Body.refresh
Expect "GET /me avec jeton -> 200" (Call GET "/me/" $null $memberAccess).Status 200
Expect "GET /me sans jeton -> 401" (Call GET "/me/").Status 401
$r = Call PATCH "/me/" @{ governorate = "Monastir" } $memberAccess
Expect "PATCH /me (gouvernorat) -> 200" $r.Status 200
Expect "  gouvernorat mis a jour" $r.Body.governorate "Monastir"
Expect "Membre sur /users (admin) -> 403" (Call GET "/users/" $null $memberAccess).Status 403

Write-Host "`n--- Verification du pharmacien par l'administrateur ---"
$r = Call POST "/login/" @{ email = $pharma.email; password = $password }
Expect "Connexion pharmacien en attente -> 200" $r.Status 200
$pharmaRefresh = $r.Body.refresh
Expect "  jeton avec statut PENDING_VERIFICATION" (Claims $r.Body.access).status "PENDING_VERIFICATION"
Expect "Pharmacien en attente sur /users -> 403" (Call GET "/users/" $null $r.Body.access).Status 403

$r = Call POST "/login/" @{ email = $cfg["MEDSHARE_ADMIN_EMAIL"]; password = $cfg["MEDSHARE_ADMIN_PASSWORD"] }
Expect "Connexion administrateur -> 200" $r.Status 200
$adminAccess = $r.Body.access
$r = Call GET "/users/?role=PHARMACIST&status=PENDING_VERIFICATION" $null $adminAccess
Expect "Liste des pharmaciens en attente -> 200" $r.Status 200
Expect "  le nouveau pharmacien y figure" ([bool]($r.Body.results | Where-Object { $_.id -eq $pharmaId })) $true
Expect "Suspension sans motif -> 400" (Call PATCH "/users/$pharmaId/status/" @{ status = "SUSPENDED" } $adminAccess).Status 400
$r = Call PATCH "/users/$pharmaId/status/" @{ status = "ACTIVE" } $adminAccess
Expect "Activation du pharmacien -> 200" $r.Status 200

$r = Call POST "/refresh/" @{ refresh = $pharmaRefresh }
Expect "Rafraichissement pharmacien -> 200" $r.Status 200
Expect "  nouveau jeton avec statut ACTIVE" (Claims $r.Body.access).status "ACTIVE"
Expect "Reutilisation de l'ancien refresh -> 401" (Call POST "/refresh/" @{ refresh = $pharmaRefresh }).Status 401

Write-Host "`n--- Deconnexion ---"
Expect "Logout -> 204" (Call POST "/logout/" @{ refresh = $memberRefresh }).Status 204
Expect "Refresh apres logout -> 401" (Call POST "/refresh/" @{ refresh = $memberRefresh }).Status 401

if ($script:failures -eq 0) { Write-Host "`nTous les tests auth-service passent." -ForegroundColor Green; exit 0 }
else { Write-Host "`n$($script:failures) test(s) en echec." -ForegroundColor Red; exit 1 }
