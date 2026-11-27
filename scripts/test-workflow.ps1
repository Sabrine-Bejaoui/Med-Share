# Workflow complet v3 : verification par le pharmacien PUIS echange donateur <-> beneficiaire sans pharmacien.
#   1. depot  2. file compacte  3. detail  4. approbation  5. catalogue  6. demande sans pharmacien
#   7. notification donateur  8-9. messages et accord  10. remise  11. article plus demandable
#   + refus : jamais au catalogue ; separation des statuts ; le pharmacien hors des demandes.
# Usage (mode conteneurs) : .\scripts\test-workflow.ps1
param([string]$Base = "http://localhost:8080/api")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\lib\api.ps1"
$cfg = Read-DotEnv
$Auth = "$Base/auth"; $Med = "$Base/medications"; $Req = "$Base/requests"; $Notif = "$Base/notifications"; $Hist = "$Base/history"

$run = Get-Random -Maximum 999999
$password = "Test-MedShare-$run"
$photos = 1..3 | ForEach-Object { $p = Join-Path $env:TEMP "medshare-wf-$run-$_.jpg"; New-TestPhoto $p; $p }

function New-Account($first, $roles, $extra = @{}) {
    $email = "$($first.ToLower()).$run@test.tn"
    Invoke-Api POST "$Auth/register/" (@{ email = $email; password = $password; first_name = $first; last_name = "Workflow";
        governorate = "Monastir"; roles = $roles; consent = $true } + $extra) | Out-Null
    $l = (Invoke-Api POST "$Auth/login/" @{ email = $email; password = $password }).Body
    return @{ Id = $l.user.id; Access = $l.access; Refresh = $l.refresh }
}
function Has($list, $pred) { return [bool]($list | Where-Object $pred) }
function Notifs($a) { Start-Sleep -Milliseconds 2500; return (Invoke-Api GET "$Notif/?limit=50" $null $a.Access).Body.results }

$donor = New-Account "Sami" @("DONOR")
$benef = New-Account "Rania" @("BENEFICIARY")
$benef2 = New-Account "Karim" @("BENEFICIARY")
$ph = New-Account "Hela" @("PHARMACIST") @{ license_number = "PH-$run" }
$admin = (Invoke-Api POST "$Auth/login/" @{ email = $cfg["MEDSHARE_ADMIN_EMAIL"]; password = $cfg["MEDSHARE_ADMIN_PASSWORD"] }).Body.access
Invoke-Api PATCH "$Auth/users/$($ph.Id)/status/" @{ status = "ACTIVE" } $admin | Out-Null
$ph.Access = (Invoke-Api POST "$Auth/refresh/" @{ refresh = $ph.Refresh }).Body.access

$fields = @{ name = "Smecta"; dci = "Diosmectite"; dosage = "3 g"; form = "SACHET"; quantity = "1"; lot_number = "SM-$run";
             expiry_date = (Get-Date).AddDays(500).ToString("yyyy-MM-dd"); packaging_intact = "true"; requires_cold_chain = "false";
             governorate = "Monastir"; description = "Boite de 30 sachets, jamais ouverte."; donor_attestation = "true" }

Write-Host "`n--- 1. Depot par le donateur ---"
$r = Invoke-UploadMany "$Med/" $fields $photos $donor.Access
Expect "Depot -> 201" $r.Status 201
$id = $r.Body.medication.id
Expect "  verification : PENDING" $r.Body.medication.verification_status "PENDING"
Expect "  disponibilite : UNAVAILABLE" $r.Body.medication.availability "UNAVAILABLE"
$mine = (Invoke-Api GET "$Med/mine/" $null $donor.Access).Body.results | Where-Object { $_.id -eq $id }
Expect "  le donateur suit le statut (Mes dons)" $mine.verification_status "PENDING"

Write-Host "`n--- 2-3. File compacte et detail pour le pharmacien ---"
$row = (Invoke-Api GET "$Med/review-queue/" $null $ph.Access).Body.results | Where-Object { $_.id -eq $id }
Expect "Apercu : nom" $row.name "Smecta"
Expect "Apercu : categorie" $row.form_label "Sachet / poudre"
Expect "Apercu : nom du donateur" $row.donor_name "Sami Workflow"
Expect "Apercu : statut PENDING" $row.verification_status "PENDING"
$d = (Invoke-Api GET "$Med/$id/" $null $ph.Access).Body
Expect "Detail : 3 photos" @($d.photo_urls).Count 3
Expect "Detail : description complete" $d.description "Boite de 30 sachets, jamais ouverte."
Expect "Detail : informations du donateur" $d.donor.last_name "Workflow"
Expect "Beneficiaire : pas d'acces au depot non verifie -> 404" (Invoke-Api GET "$Med/$id/" $null $benef.Access).Status 404
Expect "Beneficiaire : pas de demande avant approbation -> 409" (Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $id } $benef.Access).Status 409

Write-Host "`n--- 4-5. Approbation et publication ---"
$checks = @{ amm_tunisie = $true; emballage_intact = $true; peremption_conforme = $true; hors_listes_exclues = $true }
$r = Invoke-Api POST "$Med/$id/validate/" @{ checks = $checks; requires_prescription = $false } $ph.Access
Expect "Approbation -> 200" $r.Status 200
Expect "  verification : APPROVED" $r.Body.verification_status "APPROVED"
Expect "  disponibilite : AVAILABLE" $r.Body.availability "AVAILABLE"
Expect "  pharmacien enregistre" $r.Body.reviewed_by $ph.Id
Expect "  date d'approbation enregistree" ([bool]$r.Body.reviewed_at) $true
Expect "Sort de la file du pharmacien" (Has (Invoke-Api GET "$Med/review-queue/" $null $ph.Access).Body.results { $_.id -eq $id }) $false
Expect "Publie au catalogue" (Has (Invoke-Api GET "$Med/" $null $benef.Access).Body.results { $_.id -eq $id }) $true
Expect "Donateur notifie de l'approbation" (Has (Notifs $donor) { $_.type -eq "medication.validated" }) $true

Write-Host "`n--- 6-7. Demande du beneficiaire, sans pharmacien ---"
$r = Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $id; message = "Bonjour, je suis interesse par cet article. Est-il toujours disponible ?" } $benef.Access
Expect "Demander cet article -> 201" $r.Status 201
$conv = $r.Body.request.id
Expect "  statut de la demande : EN_ATTENTE (PENDING)" $r.Body.request.status "EN_ATTENTE"
Expect "  l'article reste APPROVED (axes separes)" (Invoke-Api GET "$Med/$id/" $null $benef.Access).Body.verification_status "APPROVED"
Expect "Donateur notifie de la demande" (Has (Notifs $donor) { $_.type -eq "request.created" -and $_.link -eq "/messages/$conv" }) $true
Expect "Pharmacien NON notifie de la demande" (Has (Notifs $ph) { $_.type -like "request.*" }) $false

Write-Host "`n--- 8-9. Echanges et accord ---"
Invoke-Api POST "$Req/$conv/messages/" @{ body = "Bonjour, oui, il est disponible." } $donor.Access | Out-Null
Invoke-Api POST "$Req/$conv/messages/" @{ body = "Comment pouvons-nous organiser la recuperation ?" } $benef.Access | Out-Null
$r = Invoke-Api POST "$Req/$conv/messages/" @{ body = "Samedi 10h devant la pharmacie centrale de Monastir ?" } $donor.Access
Expect "Messages echanges librement -> 201" $r.Status 201
Expect "Le beneficiaire lit 4 messages" @((Invoke-Api GET "$Req/$conv/messages/" $null $benef.Access).Body.results).Count 4
Expect "Le pharmacien n'accede pas a la conversation -> 404" (Invoke-Api GET "$Req/$conv/messages/" $null $ph.Access).Status 404
Expect "Le pharmacien n'accede pas a la demande -> 404" (Invoke-Api GET "$Req/$conv/" $null $ph.Access).Status 404
Expect "Le pharmacien ne peut pas accepter -> 403" (Invoke-Api POST "$Req/$conv/approve/" @{} $ph.Access).Status 403
$r = Invoke-Api POST "$Req/$conv/approve/" @{ reason = "Rendez-vous samedi 10h" } $donor.Access
Expect "Le donateur accepte -> APPROUVEE (ACCEPTED)" $r.Body.status "APPROUVEE"
Expect "  article RESERVED, toujours APPROVED" ("{0}/{1}" -f ($d = (Invoke-Api GET "$Med/$id/" $null $donor.Access).Body).verification_status, $d.availability) "APPROVED/RESERVED"
Expect "  retire du catalogue pendant la reservation" (Has (Invoke-Api GET "$Med/" $null $benef2.Access).Body.results { $_.id -eq $id }) $false
Expect "  autre beneficiaire : demande impossible -> 409" (Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $id } $benef2.Access).Status 409
Expect "Beneficiaire notifie de l'acceptation" (Has (Notifs $benef) { $_.type -eq "request.approved" }) $true

Write-Host "`n--- 10-11. Remise et fin de disponibilite ---"
$r = Invoke-Api POST "$Req/$conv/complete/" @{} $benef.Access
Expect "Remise confirmee -> REMISE_CONFIRMEE (COMPLETED)" $r.Body.status "REMISE_CONFIRMEE"
$d = (Invoke-Api GET "$Med/$id/" $null $donor.Access).Body
Expect "Article DONATED (verification toujours APPROVED)" ("{0}/{1}" -f $d.verification_status, $d.availability) "APPROVED/DONATED"
Expect "Absent du catalogue" (Has (Invoke-Api GET "$Med/" $null $benef2.Access).Body.results { $_.id -eq $id }) $false
Expect "Nouvelle demande impossible -> 409" (Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $id } $benef2.Access).Status 409
Expect "Donateur notifie de la remise" (Has (Notifs $donor) { $_.type -eq "request.completed" }) $true
$h = (Invoke-Api GET "$Hist/" $null $ph.Access).Body.results
Expect "Historique du pharmacien : la verification" (Has $h { $_.type -eq "medication.validated" -and $_.resource_id -eq $id }) $true
Expect "Historique du pharmacien : aucune demande" (Has $h { $_.resource_type -eq "request" }) $false

Write-Host "`n--- Refus ---"
$r = Invoke-UploadMany "$Med/" (@{} + $fields) @($photos[0]) $donor.Access
$rej = $r.Body.medication.id
$r = Invoke-Api POST "$Med/$rej/reject/" @{ reason_code = "EMBALLAGE"; comment = "Boite abimee sur la photo" } $ph.Access
Expect "Refus -> REJECTED / UNAVAILABLE" ("{0}/{1}" -f $r.Body.verification_status, $r.Body.availability) "REJECTED/UNAVAILABLE"
Expect "Jamais au catalogue" (Has (Invoke-Api GET "$Med/" $null $benef.Access).Body.results { $_.id -eq $rej }) $false
Expect "Jamais au catalogue (recherche par nom)" (Has (Invoke-Api GET "$Med/?q=Smecta" $null $benef.Access).Body.results { $_.id -eq $rej }) $false
Expect "Non demandable -> 409" (Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $rej } $benef.Access).Status 409
Expect "Donateur notifie avec le motif" (Has (Notifs $donor) { $_.type -eq "medication.rejected" -and $_.body -like "*abimee*" }) $true
Expect "Donateur voit REJECTED dans Mes dons" ((Invoke-Api GET "$Med/mine/" $null $donor.Access).Body.results | Where-Object { $_.id -eq $rej }).verification_status "REJECTED"

$photos | ForEach-Object { Remove-Item $_ -ErrorAction SilentlyContinue }
Exit-WithSummary "du workflow complet"
