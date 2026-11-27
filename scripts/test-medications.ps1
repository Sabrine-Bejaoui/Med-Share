# Test de bout en bout de medication-service (etape 3).
# Prerequis : infrastructure, auth-service (8001) et medication-service (8002) lances.
# Usage : depuis la racine du projet ->  .\scripts\test-medications.ps1

param(
    [string]$Auth = "http://127.0.0.1:8001/api/auth",
    [string]$Med = "http://127.0.0.1:8002/api/medications"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\lib\api.ps1"
$cfg = Read-DotEnv

$run = Get-Random -Maximum 999999
$password = "Test-MedShare-$run"
$photo = Join-Path $env:TEMP "medshare-boite-$run.jpg"
New-TestPhoto $photo

function Register-And-Login($prefix, $roles, $extra = @{}) {
    $body = @{ email = "$prefix.$run@test.tn"; password = $password; first_name = "Test"; last_name = $prefix;
               governorate = "Sfax"; roles = $roles; consent = $true } + $extra
    $r = Invoke-Api POST "$Auth/register/" $body
    $login = Invoke-Api POST "$Auth/login/" @{ email = $body.email; password = $password }
    return @{ Id = $r.Body.user.id; Access = $login.Body.access; Refresh = $login.Body.refresh }
}

Write-Host "`n--- Preparation des comptes ---"
$donor = Register-And-Login "donateur" @("DONOR", "BENEFICIARY")
$benef = Register-And-Login "beneficiaire" @("BENEFICIARY")
$pharma = Register-And-Login "pharmacien" @("PHARMACIST") @{ license_number = "PH-$run" }
$admin = Invoke-Api POST "$Auth/login/" @{ email = $cfg["MEDSHARE_ADMIN_EMAIL"]; password = $cfg["MEDSHARE_ADMIN_PASSWORD"] }
Expect "Comptes crees et connectes" ([bool]($donor.Access -and $benef.Access -and $pharma.Access -and $admin.Body.access)) $true

$valid = @{
    name = "Doliprane"; dci = "Paracetamol"; dosage = "1000 mg"; form = "COMPRIME"; quantity = "2";
    lot_number = "LOT-$run"; expiry_date = (Get-Date).AddDays(400).ToString("yyyy-MM-dd");
    packaging_intact = "true"; requires_cold_chain = "false"; governorate = "Sfax"; donor_attestation = "true"
}

Write-Host "`n--- Depot par le donateur ---"
Expect "GET /meta (public) -> 200" (Invoke-Api GET "$Med/meta/").Status 200
$r = Invoke-Upload "$Med/" $valid $photo $donor.Access
Expect "Depot valide -> 201" $r.Status 201
Expect "  statut SOUMIS" $r.Body.medication.status "SOUMIS"
$medId = $r.Body.medication.id
$photoUrl = $r.Body.medication.photo_url

$bad = $valid.Clone(); $bad.expiry_date = (Get-Date).AddDays(20).ToString("yyyy-MM-dd")
Expect "Peremption trop proche -> 400" (Invoke-Upload "$Med/" $bad $photo $donor.Access).Status 400
$bad = $valid.Clone(); $bad.requires_cold_chain = "true"
Expect "Chaine du froid -> 400" (Invoke-Upload "$Med/" $bad $photo $donor.Access).Status 400
$bad = $valid.Clone(); $bad.packaging_intact = "false"
Expect "Emballage entame -> 400" (Invoke-Upload "$Med/" $bad $photo $donor.Access).Status 400
Expect "Sans photo -> 400" (Invoke-Upload "$Med/" $valid $null $donor.Access).Status 400
Expect "Depot par un beneficiaire seul -> 403" (Invoke-Upload "$Med/" $valid $photo $benef.Access).Status 403
Expect "Photo accessible -> 200" (Invoke-WebRequest (([Uri]$Med).GetLeftPart("Authority") + $photoUrl) -UseBasicParsing).StatusCode 200

Write-Host "`n--- Invisible tant que non valide ---"
$r = Invoke-Api GET "$Med/" $null $benef.Access
Expect "Catalogue beneficiaire -> 200" $r.Status 200
Expect "  le depot SOUMIS n'y figure pas" ([bool]($r.Body.results | Where-Object { $_.id -eq $medId })) $false
Expect "Detail du depot SOUMIS par un beneficiaire -> 404" (Invoke-Api GET "$Med/$medId/" $null $benef.Access).Status 404
Expect "Detail par le donateur proprietaire -> 200" (Invoke-Api GET "$Med/$medId/" $null $donor.Access).Status 200

Write-Host "`n--- Le pharmacien decide ---"
Expect "File de verification par un pharmacien EN ATTENTE -> 403" (Invoke-Api GET "$Med/review-queue/" $null $pharma.Access).Status 403
Invoke-Api PATCH "$Auth/users/$($pharma.Id)/status/" @{ status = "ACTIVE" } $admin.Body.access | Out-Null
$pharma.Access = (Invoke-Api POST "$Auth/refresh/" @{ refresh = $pharma.Refresh }).Body.access
Expect "Pharmacien active (jeton ACTIVE)" (Get-Claims $pharma.Access).status "ACTIVE"

$r = Invoke-Api GET "$Med/review-queue/" $null $pharma.Access
Expect "File de verification -> 200" $r.Status 200
Expect "  le depot y figure" ([bool]($r.Body.results | Where-Object { $_.id -eq $medId })) $true
Expect "Validation par le donateur -> 403" (Invoke-Api POST "$Med/$medId/validate/" @{ checks = @{}; requires_prescription = $false } $donor.Access).Status 403

$checks = @{ amm_tunisie = $true; emballage_intact = $true; peremption_conforme = $true; hors_listes_exclues = $false }
Expect "Validation sans toutes les attestations -> 400" (Invoke-Api POST "$Med/$medId/validate/" @{ checks = $checks; requires_prescription = $false } $pharma.Access).Status 400
$checks.hors_listes_exclues = $true
$r = Invoke-Api POST "$Med/$medId/validate/" @{ checks = $checks; requires_prescription = $false; note = "Boite conforme" } $pharma.Access
Expect "Validation par le pharmacien -> 200" $r.Status 200
Expect "  statut VALIDE" $r.Body.status "VALIDE"
Expect "Double validation -> 409" (Invoke-Api POST "$Med/$medId/validate/" @{ checks = $checks; requires_prescription = $false } $pharma.Access).Status 409

$r = Invoke-Api GET "$Med/" $null $benef.Access
Expect "Le medicament VALIDE apparait au catalogue" ([bool]($r.Body.results | Where-Object { $_.id -eq $medId })) $true
$r = Invoke-Api GET "$Med/$medId/" $null $benef.Access
Expect "Detail par un beneficiaire -> 200" $r.Status 200
Expect "  identifiant du donateur masque" ($null -eq $r.Body.donor_id) $true

Write-Host "`n--- Refus motive ---"
$r = Invoke-Upload "$Med/" ($valid + @{}) $photo $donor.Access
$med2 = $r.Body.medication.id
Expect "Refus sans motif -> 400" (Invoke-Api POST "$Med/$med2/reject/" @{} $pharma.Access).Status 400
$r = Invoke-Api POST "$Med/$med2/reject/" @{ reason_code = "PHOTO"; comment = "Lot illisible" } $pharma.Access
Expect "Refus motive -> 200" $r.Status 200
Expect "  statut REFUSE" $r.Body.status "REFUSE"
$r = Invoke-Api GET "$Med/mine/" $null $donor.Access
$mine = $r.Body.results | Where-Object { $_.id -eq $med2 }
Expect "Le donateur voit le motif du refus" ([bool]$mine.rejection_reason) $true

Write-Host "`n--- Retrait par le donateur ---"
Expect "Retrait par un autre utilisateur -> 403" (Invoke-Api POST "$Med/$medId/withdraw/" @{} $benef.Access).Status 403
$r = Invoke-Api POST "$Med/$medId/withdraw/" @{} $donor.Access
Expect "Retrait par le donateur -> 200" $r.Status 200
$r = Invoke-Api GET "$Med/" $null $benef.Access
Expect "  retire du catalogue" ([bool]($r.Body.results | Where-Object { $_.id -eq $medId })) $false

Remove-Item $photo -ErrorAction SilentlyContinue
Exit-WithSummary "medication-service"
