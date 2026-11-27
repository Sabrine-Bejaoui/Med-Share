# Tests de bout en bout des nouvelles fonctionnalites :
#   1. changement de mot de passe (donateur, beneficiaire, pharmacien)
#   2. validation -> publication au catalogue + notification
#   3. refus motive + notification
#   4. conversation donateur <-> beneficiaire
#   5. photos multiples
#   6. securite
# Usage (mode conteneurs) : .\scripts\test-features.ps1
param([string]$Base = "http://localhost:8080/api")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\lib\api.ps1"
$cfg = Read-DotEnv
$Auth = "$Base/auth"; $Med = "$Base/medications"; $Eq = "$Base/equipment"; $Req = "$Base/requests"; $Notif = "$Base/notifications"

$run = Get-Random -Maximum 999999
$password = "Test-MedShare-$run"
$photos = 1..7 | ForEach-Object { $p = Join-Path $env:TEMP "medshare-feat-$run-$_.jpg"; New-TestPhoto $p; $p }
$notImage = Join-Path $env:TEMP "medshare-feat-$run.txt"; Set-Content $notImage "pas une image"

function New-Account($prefix, $roles, $extra = @{}) {
    $email = "$prefix.$run@test.tn"
    $body = @{ email = $email; password = $password; first_name = $prefix; last_name = "Test"; governorate = "Nabeul";
               roles = $roles; consent = $true } + $extra
    $r = Invoke-Api POST "$Auth/register/" $body
    $l = (Invoke-Api POST "$Auth/login/" @{ email = $email; password = $password }).Body
    return @{ Id = $r.Body.user.id; Email = $email; Access = $l.access; Refresh = $l.refresh; Password = $password }
}
function Has($list, $pred) { return [bool]($list | Where-Object $pred) }
function With($h, $k, $v) { $c = $h.Clone(); $c[$k] = $v; return $c }
function Notifs($acct) { Start-Sleep -Milliseconds 2500; return (Invoke-Api GET "$Notif/?limit=50" $null $acct.Access).Body }

$donor = New-Account "donateur" @("DONOR", "BENEFICIARY")
$benef = New-Account "beneficiaire" @("BENEFICIARY")
$intrus = New-Account "intrus" @("BENEFICIARY")
$ph = New-Account "pharmacien" @("PHARMACIST") @{ license_number = "PH-$run" }
$admin = (Invoke-Api POST "$Auth/login/" @{ email = $cfg["MEDSHARE_ADMIN_EMAIL"]; password = $cfg["MEDSHARE_ADMIN_PASSWORD"] }).Body.access
Invoke-Api PATCH "$Auth/users/$($ph.Id)/status/" @{ status = "ACTIVE" } $admin | Out-Null
$ph.Access = (Invoke-Api POST "$Auth/refresh/" @{ refresh = $ph.Refresh }).Body.access
$ph.Refresh = $null
$l = (Invoke-Api POST "$Auth/login/" @{ email = $ph.Email; password = $password }).Body
$ph.Access = $l.access; $ph.Refresh = $l.refresh

# =====================================================================
Write-Host "`n=== Test 1 : changement de mot de passe ==="
foreach ($a in @(@("Donateur", $donor), @("Beneficiaire", $benef), @("Pharmacien", $ph))) {
    $label, $acct = $a
    $new = "Nouveau-Mdp-$run-$label"
    Expect "$label : mot de passe actuel faux -> 400" (Invoke-Api POST "$Auth/me/password/" @{ current_password = "faux-faux-faux"; new_password = $new; new_password_confirm = $new } $acct.Access).Status 400
    Expect "$label : confirmation differente -> 400" (Invoke-Api POST "$Auth/me/password/" @{ current_password = $acct.Password; new_password = $new; new_password_confirm = "$new-x" } $acct.Access).Status 400
    $weak = Invoke-Api POST "$Auth/me/password/" @{ current_password = $acct.Password; new_password = "12345678"; new_password_confirm = "12345678" } $acct.Access
    Expect "$label : mot de passe faible -> 400" $weak.Status 400
    $other = (Invoke-Api POST "$Auth/login/" @{ email = $acct.Email; password = $acct.Password }).Body.refresh
    $r = Invoke-Api POST "$Auth/me/password/" @{ current_password = $acct.Password; new_password = $new; new_password_confirm = $new } $acct.Access
    Expect "$label : changement -> 200" $r.Status 200
    Expect "$label : aucune donnee de mot de passe dans la reponse" ([bool]($r.Body.user.PSObject.Properties.Name -match "password_hash")) $false
    Expect "$label : autre session invalidee -> 401" (Invoke-Api POST "$Auth/refresh/" @{ refresh = $other }).Status 401
    Expect "$label : ancien mot de passe refuse -> 401" (Invoke-Api POST "$Auth/login/" @{ email = $acct.Email; password = $acct.Password }).Status 401
    Expect "$label : nouveau mot de passe accepte -> 200" (Invoke-Api POST "$Auth/login/" @{ email = $acct.Email; password = $new }).Status 200
    $acct.Access = $r.Body.access; $acct.Refresh = $r.Body.refresh; $acct.Password = $new
}

# =====================================================================
Write-Host "`n=== Test 5 : photos multiples ==="
$medFields = @{ name = "Doliprane"; dci = "Paracetamol"; dosage = "500 mg"; form = "COMPRIME"; quantity = "2";
                lot_number = "LOT-$run"; expiry_date = (Get-Date).AddDays(400).ToString("yyyy-MM-dd");
                packaging_intact = "true"; requires_cold_chain = "false"; governorate = "Nabeul"; donor_attestation = "true" }
Expect "Sans photo -> 400" (Invoke-UploadMany "$Med/" $medFields @() $donor.Access).Status 400
Expect "7 photos -> 400" (Invoke-UploadMany "$Med/" $medFields $photos $donor.Access).Status 400
Expect "Fichier non image -> 400" (Invoke-UploadMany "$Med/" $medFields @($photos[0], $notImage) $donor.Access).Status 400
$r = Invoke-UploadMany "$Med/" $medFields $photos[0..3] $donor.Access
Expect "Depot avec 4 photos -> 201" $r.Status 201
$medId = $r.Body.medication.id
Expect "  4 photos enregistrees" @($r.Body.medication.photo_urls).Count 4
$r = Invoke-Api DELETE "$Med/$medId/photos/1/" $null $donor.Access
Expect "Retrait d'une photo -> 3 photos" @($r.Body.photo_urls).Count 3
$r = Invoke-UploadMany "$Med/$medId/photos/" @{} @($photos[4]) $donor.Access
Expect "Ajout d'une photo -> 4 photos" @($r.Body.photo_urls).Count 4
Expect "Ajout par un autre utilisateur -> 403" (Invoke-UploadMany "$Med/$medId/photos/" @{} @($photos[5]) $benef.Access).Status 403
$ok = ($r.Body.photo_urls | ForEach-Object { (Invoke-WebRequest ("http://localhost:8080" + $_) -UseBasicParsing).StatusCode -eq 200 }) -notcontains $false
Expect "Toutes les photos sont servies" $ok $true

# =====================================================================
Write-Host "`n=== Test 2 : validation -> catalogue ==="
$n = Notifs $ph
Expect "Pharmacien notifie du nouveau depot" (Has $n.results { $_.type -eq "medication.submitted" -and $_.body -like "*Doliprane*" }) $true
$q = (Invoke-Api GET "$Med/review-queue/" $null $ph.Access).Body.results | Where-Object { $_.id -eq $medId }
Expect "Depot dans la file du pharmacien avec 4 photos" @($q.photo_urls).Count 4
Expect "Invisible au catalogue avant validation" (Has (Invoke-Api GET "$Med/" $null $benef.Access).Body.results { $_.id -eq $medId }) $false
$checks = @{ amm_tunisie = $true; emballage_intact = $true; peremption_conforme = $true; hors_listes_exclues = $true }
Expect "Validation par un beneficiaire -> 403" (Invoke-Api POST "$Med/$medId/validate/" @{ checks = $checks; requires_prescription = $false } $benef.Access).Status 403
$r = Invoke-Api POST "$Med/$medId/validate/" @{ checks = $checks; requires_prescription = $false } $ph.Access
Expect "Validation par le pharmacien -> 200" $r.Status 200
Expect "  pharmacien et date enregistres" ([bool]($r.Body.reviewed_by -eq $ph.Id -and $r.Body.reviewed_at)) $true
Expect "Double validation -> 409" (Invoke-Api POST "$Med/$medId/validate/" @{ checks = $checks; requires_prescription = $false } $ph.Access).Status 409
$cat = (Invoke-Api GET "$Med/" $null $benef.Access).Body.results | Where-Object { $_.id -eq $medId }
Expect "Publie une seule fois au catalogue" @($cat).Count 1
Expect "  galerie visible au catalogue (4 photos)" @($cat.photo_urls).Count 4
$n = Notifs $donor
Expect "Donateur notifie de la validation" (Has $n.results { $_.type -eq "medication.validated" }) $true
Expect "Photos non modifiables apres validation -> 409" (Invoke-UploadMany "$Med/$medId/photos/" @{} @($photos[5]) $donor.Access).Status 409

# =====================================================================
Write-Host "`n=== Test 3 : refus motive ==="
$med2 = (Invoke-UploadMany "$Med/" (With $medFields "lot_number" "REF-$run") @($photos[0]) $donor.Access).Body.medication.id
$r = Invoke-Api POST "$Med/$med2/reject/" @{ reason_code = "PHOTO"; comment = "Lot illisible" } $ph.Access
Expect "Refus -> REFUSE" $r.Body.status "REFUSE"
Expect "Absent du catalogue" (Has (Invoke-Api GET "$Med/" $null $benef.Access).Body.results { $_.id -eq $med2 }) $false
Expect "Detail invisible pour un beneficiaire -> 404" (Invoke-Api GET "$Med/$med2/" $null $benef.Access).Status 404
$n = Notifs $donor
Expect "Donateur notifie avec le motif" (Has $n.results { $_.type -eq "medication.rejected" -and $_.body -like "*Lot illisible*" }) $true
Expect "Donateur consulte le motif" ((Invoke-Api GET "$Med/$med2/" $null $donor.Access).Body.rejection_reason -like "*Lot illisible*") $true

# =====================================================================
Write-Host "`n=== Test 4 : conversation (equipement) ==="
$eqFields = @{ title = "Lit medical electrique"; category = "LIT_MEDICAL"; condition = "BON"; governorate = "Nabeul"; donor_attestation = "true" }
$r = Invoke-UploadMany "$Eq/" $eqFields $photos[0..1] $donor.Access
$eqId = $r.Body.equipment.id
Expect "Equipement publie avec 2 photos" @($r.Body.equipment.photo_urls).Count 2
$first = "Bonjour, je suis interesse par cet article. Est-il toujours disponible ?"
$r = Invoke-Api POST "$Req/" @{ resource_type = "equipment"; resource_id = $eqId; message = $first } $benef.Access
Expect "Contacter le donateur -> 201" $r.Status 201
$conv = $r.Body.request.id
$r = Invoke-Api POST "$Req/" @{ resource_type = "equipment"; resource_id = $eqId; message = "encore" } $benef.Access
Expect "Deuxieme clic -> meme conversation (200)" ([bool]($r.Status -eq 200 -and $r.Body.request.id -eq $conv)) $true
$n = Notifs $donor
Expect "Donateur notifie de la nouvelle demande" (Has $n.results { $_.type -eq "request.created" -and $_.link -eq "/messages/$conv" }) $true
$list = (Invoke-Api GET "$Req/conversations/" $null $donor.Access).Body.results | Where-Object { $_.id -eq $conv }
Expect "Conversation dans la liste du donateur, 1 non lu" $list.unread 1
$m = (Invoke-Api GET "$Req/$conv/messages/" $null $donor.Access).Body
Expect "Donateur lit le premier message" $m.results[0].body $first
Expect "  participants identifies (prenom + initiale)" $m.conversation.participants.beneficiary "beneficiaire T."
$r = Invoke-Api POST "$Req/$conv/messages/" @{ body = "Bonjour, oui, il est disponible." } $donor.Access
Expect "Reponse du donateur -> 201" $r.Status 201
Expect "Message vide refuse -> 400" (Invoke-Api POST "$Req/$conv/messages/" @{ body = "   " } $donor.Access).Status 400
Expect "Beneficiaire : 1 message non lu" (Invoke-Api GET "$Req/conversations/unread/" $null $benef.Access).Body.unread 1
$n = Notifs $benef
Expect "Beneficiaire notifie du nouveau message" (Has $n.results { $_.type -eq "message.sent" }) $true
Expect "  sans le contenu du message" (Has $n.results { $_.body -like "*disponible*" }) $false
$m = (Invoke-Api GET "$Req/$conv/messages/" $null $benef.Access).Body
Expect "Beneficiaire recoit la reponse" ($m.results | Select-Object -Last 1).body "Bonjour, oui, il est disponible."
$m = (Invoke-Api GET "$Req/$conv/messages/" $null $donor.Access).Body
Expect "Accuse de lecture (lu par le beneficiaire)" ($m.results | Where-Object { $_.from_me } | Select-Object -Last 1).read $true
$relog = (Invoke-Api POST "$Auth/login/" @{ email = $benef.Email; password = $benef.Password }).Body.access
Expect "Historique conserve apres reconnexion" @((Invoke-Api GET "$Req/$conv/messages/" $null $relog).Body.results).Count 2
Expect "Donateur accepte la demande -> APPROUVEE" (Invoke-Api POST "$Req/$conv/approve/" @{} $donor.Access).Body.status "APPROUVEE"
$n = Notifs $benef
Expect "Beneficiaire notifie de l'acceptation" (Has $n.results { $_.type -eq "request.approved" }) $true
Expect "Remise confirmee -> REMISE_CONFIRMEE" (Invoke-Api POST "$Req/$conv/complete/" @{} $benef.Access).Body.status "REMISE_CONFIRMEE"
Expect "Conversation archivee apres remise -> 409" (Invoke-Api POST "$Req/$conv/messages/" @{ body = "merci" } $benef.Access).Status 409

Write-Host "`n=== Test 4 bis : conversation (medicament approuve, sans le pharmacien) ==="
$r = Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $medId; message = "Pour un traitement en cours" } $benef.Access
Expect "Demande du medicament approuve -> 201" $r.Status 201
$mconv = $r.Body.request.id
Expect "Discussion ouverte immediatement -> 201" (Invoke-Api POST "$Req/$mconv/messages/" @{ body = "Bonjour, est-il disponible ?" } $benef.Access).Status 201
Expect "Le pharmacien ne decide pas -> 403" (Invoke-Api POST "$Req/$mconv/approve/" @{} $ph.Access).Status 403
Expect "Le beneficiaire ne decide pas -> 403" (Invoke-Api POST "$Req/$mconv/approve/" @{} $benef.Access).Status 403
Expect "Le donateur accepte -> 200" (Invoke-Api POST "$Req/$mconv/approve/" @{} $donor.Access).Status 200
Expect "Discussion toujours ouverte apres acceptation -> 201" (Invoke-Api POST "$Req/$mconv/messages/" @{ body = "Merci ! Quand puis-je passer ?" } $benef.Access).Status 201

# =====================================================================
Write-Host "`n=== Test 6 : securite ==="
Expect "Un tiers ne lit pas la conversation -> 404" (Invoke-Api GET "$Req/$conv/messages/" $null $intrus.Access).Status 404
Expect "Un tiers n'ecrit pas dans la conversation -> 404" (Invoke-Api POST "$Req/$mconv/messages/" @{ body = "spam" } $intrus.Access).Status 404
Expect "Le pharmacien ne lit pas les messages prives -> 404" (Invoke-Api GET "$Req/$mconv/messages/" $null $ph.Access).Status 404
Expect "Conversation inexistante -> 404" (Invoke-Api GET "$Req/$([guid]::NewGuid())/messages/" $null $benef.Access).Status 404
Expect "Un tiers ne modifie pas le statut -> 403" (Invoke-Api POST "$Req/$mconv/cancel/" @{} $intrus.Access).Status 403
$pending = (Invoke-UploadMany "$Med/" (With $medFields "lot_number" "PEN-$run") @($photos[0]) $donor.Access).Body.medication.id
Expect "Article non valide non demandable -> 409" (Invoke-Api POST "$Req/" @{ resource_type = "medication"; resource_id = $pending } $benef.Access).Status 409
Expect "Le donateur ne valide pas son propre article -> 403" (Invoke-Api POST "$Med/$pending/validate/" @{ checks = $checks; requires_prescription = $false } $donor.Access).Status 403
$myNotif = (Invoke-Api GET "$Notif/" $null $benef.Access).Body.results[0].id
Expect "Un tiers ne marque pas la notification d'autrui -> 404" (Invoke-Api POST "$Notif/$myNotif/read/" @{} $intrus.Access).Status 404
$before = (Invoke-Api GET "$Notif/unread/" $null $benef.Access).Body.unread
Invoke-Api POST "$Notif/$myNotif/read/" @{} $benef.Access | Out-Null
Expect "Marquer comme lue decremente le compteur" ((Invoke-Api GET "$Notif/unread/" $null $benef.Access).Body.unread) ($before - 1)
Invoke-Api POST "$Notif/read-all/" @{} $benef.Access | Out-Null
Expect "Tout marquer comme lu -> 0" (Invoke-Api GET "$Notif/unread/" $null $benef.Access).Body.unread 0

$photos + $notImage | ForEach-Object { Remove-Item $_ -ErrorAction SilentlyContinue }
Exit-WithSummary "des nouvelles fonctionnalites"
