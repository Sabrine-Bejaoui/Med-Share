# Test de bout en bout des circuits complets : equipements, demandes, decisions, remise, historique.
# Prerequis : tous les services lances (.\scripts\start-all.ps1).
# Usage : depuis la racine du projet ->  .\scripts\test-flows.ps1

param(
    [string]$Auth = "http://127.0.0.1:8001/api/auth",
    [string]$Med = "http://127.0.0.1:8002/api/medications",
    [string]$Eq = "http://127.0.0.1:8003/api/equipment",
    [string]$Req = "http://127.0.0.1:8004/api/requests",
    [string]$Hist = "http://127.0.0.1:8005/api/history"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\lib\api.ps1"
$cfg = Read-DotEnv

$run = Get-Random -Maximum 999999
$password = "Test-MedShare-$run"
$photo = Join-Path $env:TEMP "medshare-flow-$run.jpg"
New-TestPhoto $photo

function New-Account($prefix, $roles, $extra = @{}) {
    $email = "$prefix.$run@test.tn"
    $body = @{ email = $email; password = $password; first_name = "Test"; last_name = $prefix; phone = "+21622123456";
               governorate = "Sousse"; roles = $roles; consent = $true } + $extra
    $r = Invoke-Api POST "$Auth/register/" $body
    $login = Invoke-Api POST "$Auth/login/" @{ email = $email; password = $password }
    return @{ Id = $r.Body.user.id; Email = $email; Access = $login.Body.access; Refresh = $login.Body.refresh }
}
function Find($list, $id) { return $list | Where-Object { $_.id -eq $id } }

Write-Host "`n--- Comptes ---"
$donor = New-Account "donateur" @("DONOR", "BENEFICIARY")
$b1 = New-Account "benef1" @("BENEFICIARY")
$b2 = New-Account "benef2" @("BENEFICIARY")
$ph = New-Account "pharma" @("PHARMACIST") @{ license_number = "PH-$run" }
$admin = (Invoke-Api POST "$Auth/login/" @{ email = $cfg["MEDSHARE_ADMIN_EMAIL"]; password = $cfg["MEDSHARE_ADMIN_PASSWORD"] }).Body.access
Invoke-Api PATCH "$Auth/users/$($ph.Id)/status/" @{ status = "ACTIVE" } $admin | Out-Null
$ph.Access = (Invoke-Api POST "$Auth/refresh/" @{ refresh = $ph.Refresh }).Body.access
Expect "Comptes prets (pharmacien active)" (Get-Claims $ph.Access).status "ACTIVE"

Write-Host "`n--- Equipement : publication immediate ---"
$eqFields = @{ title = "Fauteuil roulant pliable"; category = "FAUTEUIL_ROULANT"; condition = "BON";
               governorate = "Sousse"; description = "Utilise 6 mois"; donor_attestation = "true" }
$r = Invoke-Upload "$Eq/" $eqFields $photo $donor.Access
Expect "Publication -> 201" $r.Status 201
Expect "  statut DISPONIBLE" $r.Body.equipment.status "DISPONIBLE"
$eqId = $r.Body.equipment.id
Expect "Publication par un beneficiaire seul -> 403" (Invoke-Upload "$Eq/" $eqFields $photo $b1.Access).Status 403
Expect "Visible immediatement au catalogue" ([bool](Find (Invoke-Api GET "$Eq/" $null $b1.Access).Body.results $eqId)) $true

Write-Host "`n--- Equipement : demandes, decision du DONATEUR ---"
$r = Invoke-Api POST "$Req/" @{ resource_type = "equipment"; resource_id = $eqId; message = "Pour ma mere" } $b1.Access
Expect "Demande benef1 -> 201" $r.Status 201
$rq1 = $r.Body.request.id
$dup = Invoke-Api POST "$Req/" @{ resource_type = "equipment"; resource_id = $eqId } $b1.Access
Expect "Doublon benef1 -> 200 (conversation existante reutilisee)" $dup.Status 200
Expect "  meme demande, pas de doublon" $dup.Body.request.id $rq1
Expect "Demande de son propre don -> 400" (Invoke-Api POST "$Req/" @{ resource_type = "equipment"; resource_id = $eqId } $donor.Access).Status 400
$rq2 = (Invoke-Api POST "$Req/" @{ resource_type = "equipment"; resource_id = $eqId } $b2.Access).Body.request.id
Expect "Le pharmacien ne decide pas des equipements -> 403" (Invoke-Api POST "$Req/$rq1/approve/" @{} $ph.Access).Status 403
$inc = (Invoke-Api GET "$Req/incoming/" $null $donor.Access).Body.results
Expect "Le donateur recoit les 2 demandes" (@($inc | Where-Object { $_.resource_id -eq $eqId })).Count 2
$r = Invoke-Api POST "$Req/$rq1/approve/" @{ reason = "OK" } $donor.Access
Expect "Approbation par le donateur -> 200" $r.Status 200
Expect "  statut APPROUVEE" $r.Body.status "APPROUVEE"
Expect "Equipement RESERVE" (Invoke-Api GET "$Eq/$eqId/" $null $donor.Access).Body.status "RESERVE"
Expect "Retire du catalogue" ([bool](Find (Invoke-Api GET "$Eq/" $null $b2.Access).Body.results $eqId)) $false
Expect "Demande benef2 refusee automatiquement" (Invoke-Api GET "$Req/$rq2/" $null $b2.Access).Body.status "REFUSEE"
$r = Invoke-Api GET "$Req/$rq1/" $null $b1.Access
Expect "Coordonnees du donateur visibles apres approbation" $r.Body.contacts.other_party.email $donor.Email
Expect "Un tiers ne voit pas la demande -> 404" (Invoke-Api GET "$Req/$rq1/" $null $b2.Access).Status 404
$r = Invoke-Api POST "$Req/$rq1/complete/" @{} $b1.Access
Expect "Remise confirmee -> 200" $r.Body.status "REMISE_CONFIRMEE"
Expect "Equipement REMIS" (Invoke-Api GET "$Eq/$eqId/" $null $donor.Access).Body.status "REMIS"

Write-Host "`n--- Medicament : verifie par le PHARMACIEN, demande geree par le DONATEUR ---"
$medFields = @{ name = "Augmentin"; dci = "Amoxicilline"; dosage = "1 g"; form = "COMPRIME"; quantity = "1";
                lot_number = "L-$run"; expiry_date = (Get-Date).AddDays(300).ToString("yyyy-MM-dd");
                packaging_intact = "true"; requires_cold_chain = "false"; governorate = "Sousse"; donor_attestation = "true" }
$medId = (Invoke-Upload "$Med/" $medFields $photo $donor.Access).Body.medication.id
Expect "Demande sur un medicament non valide -> 409" (Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $medId } $b1.Access).Status 409
$checks = @{ amm_tunisie = $true; emballage_intact = $true; peremption_conforme = $true; hors_listes_exclues = $true }
Invoke-Api POST "$Med/$medId/validate/" @{ checks = $checks; requires_prescription = $true } $ph.Access | Out-Null
Expect "Sans attestation d'ordonnance -> 400" (Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $medId } $b1.Access).Status 400
$r = Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $medId; prescription_attested = $true } $b1.Access
Expect "Demande avec ordonnance -> 201" $r.Status 201
$rqm = $r.Body.request.id
Expect "Le pharmacien ne decide plus des demandes -> 403" (Invoke-Api POST "$Req/$rqm/approve/" @{} $ph.Access).Status 403
Expect "Ancienne file des demandes du pharmacien supprimee -> 404" (Invoke-Api GET "$Req/pharmacist-queue/" $null $ph.Access).Status 404
$r = Invoke-Api POST "$Req/$rqm/approve/" @{ reason = "Ordonnance a presenter" } $donor.Access
Expect "Acceptation par le donateur -> 200" $r.Status 200
Expect "Medicament RESERVE" (Invoke-Api GET "$Med/$medId/" $null $ph.Access).Body.status "RESERVE"
$r = Invoke-Api POST "$Req/$rqm/cancel/" @{ reason = "Plus besoin" } $b1.Access
Expect "Annulation par le beneficiaire -> ANNULEE" $r.Body.status "ANNULEE"
Expect "Medicament de nouveau VALIDE" (Invoke-Api GET "$Med/$medId/" $null $ph.Access).Body.status "VALIDE"

Write-Host "`n--- Moderation par l'administrateur ---"
$eq2 = (Invoke-Upload "$Eq/" $eqFields $photo $donor.Access).Body.equipment.id
Expect "Retrait admin sans motif -> 400" (Invoke-Api POST "$Eq/$eq2/remove/" @{} $admin).Status 400
$r = Invoke-Api POST "$Eq/$eq2/remove/" @{ reason = "Annonce en double" } $admin
Expect "Retrait admin motive -> RETIRE" $r.Body.status "RETIRE"
Expect "Retrait admin par un donateur -> 403" (Invoke-Api POST "$Eq/$eqId/remove/" @{ reason = "test test" } $donor.Access).Status 403

Write-Host "`n--- Historique (RabbitMQ -> audit-service) ---"
Start-Sleep -Seconds 3
$all = (Invoke-Api GET "$Hist/" $null $admin).Body.results
Expect "Admin : approbation tracee" ([bool]($all | Where-Object { $_.type -eq "request.approved" -and $_.resource_id -eq $rq1 })) $true
Expect "Admin : retrait admin trace" ([bool]($all | Where-Object { $_.type -eq "equipment.removed" -and $_.resource_id -eq $eq2 })) $true
$phHist = (Invoke-Api GET "$Hist/" $null $ph.Access).Body.results
Expect "Pharmacien : pas d'evenement equipement" (@($phHist | Where-Object { $_.resource_type -eq "equipment" })).Count 0
Expect "Pharmacien : validation du medicament tracee" ([bool]($phHist | Where-Object { $_.type -eq "medication.validated" -and $_.resource_id -eq $medId })) $true
Expect "Beneficiaire sur l'historique global -> 403" (Invoke-Api GET "$Hist/" $null $b1.Access).Status 403
$mine = (Invoke-Api GET "$Hist/mine/" $null $b1.Access).Body.results
Expect "Mon historique : demande envoyee" ([bool]($mine | Where-Object { $_.type -eq "request.created" })) $true

Remove-Item $photo -ErrorAction SilentlyContinue
Exit-WithSummary "des circuits complets"
