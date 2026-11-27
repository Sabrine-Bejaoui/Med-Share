# Cree des comptes et des donnees de demonstration (idempotent pour les comptes).
# Mot de passe des comptes demo : variable MEDSHARE_DEMO_PASSWORD du fichier .env
# Usage : services lances, puis ->  .\scripts\seed-demo.ps1
param(
    [string]$Auth = "http://127.0.0.1:8001/api/auth",
    [string]$Med = "http://127.0.0.1:8002/api/medications",
    [string]$Eq = "http://127.0.0.1:8003/api/equipment"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\lib\api.ps1"
$cfg = Read-DotEnv
$password = $cfg["MEDSHARE_DEMO_PASSWORD"]
if (-not $password) { throw "Ajoutez MEDSHARE_DEMO_PASSWORD dans .env" }

function Ensure-Account($email, $first, $last, $roles, $gov, $extra = @{}) {
    $body = @{ email = $email; password = $password; first_name = $first; last_name = $last; phone = "+21698000000";
               governorate = $gov; roles = $roles; consent = $true } + $extra
    $r = Invoke-Api POST "$Auth/register/" $body
    if ($r.Status -ne 201 -and $r.Status -ne 409) { throw "Inscription $email : $($r.Status)" }
    $login = Invoke-Api POST "$Auth/login/" @{ email = $email; password = $password }
    return @{ Id = $login.Body.user.id; Access = $login.Body.access; Refresh = $login.Body.refresh; New = ($r.Status -eq 201) }
}

function New-Photo($text, $color) {
    Add-Type -AssemblyName System.Drawing
    $path = Join-Path $env:TEMP ("medshare-demo-" + [guid]::NewGuid().ToString("N") + ".jpg")
    $bmp = New-Object Drawing.Bitmap 640, 480
    $g = [Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = "AntiAlias"
    $g.Clear([Drawing.Color]::FromArgb(240, 246, 250))
    $brush = New-Object Drawing.SolidBrush ([Drawing.ColorTranslator]::FromHtml($color))
    $g.FillRectangle($brush, 120, 110, 400, 260)
    $font = New-Object Drawing.Font "Segoe UI", 26, ([Drawing.FontStyle]::Bold)
    $fmt = New-Object Drawing.StringFormat; $fmt.Alignment = "Center"; $fmt.LineAlignment = "Center"
    $g.DrawString($text, $font, [Drawing.Brushes]::White, (New-Object Drawing.RectangleF 120, 110, 400, 260), $fmt)
    $bmp.Save($path, [Drawing.Imaging.ImageFormat]::Jpeg); $g.Dispose(); $bmp.Dispose()
    return $path
}

Write-Host "Comptes de demonstration..."
$donor = Ensure-Account "donateur@demo.tn" "Amira" "Ben Salah" @("DONOR", "BENEFICIARY") "Sfax"
$benef = Ensure-Account "beneficiaire@demo.tn" "Youssef" "Trabelsi" @("BENEFICIARY") "Tunis"
$pharma = Ensure-Account "pharmacien@demo.tn" "Leila" "Gharbi" @("PHARMACIST") "Tunis" @{ license_number = "TN-PH-2048" }
$admin = (Invoke-Api POST "$Auth/login/" @{ email = $cfg["MEDSHARE_ADMIN_EMAIL"]; password = $cfg["MEDSHARE_ADMIN_PASSWORD"] }).Body.access
Invoke-Api PATCH "$Auth/users/$($pharma.Id)/status/" @{ status = "ACTIVE" } $admin | Out-Null
$pharma.Access = (Invoke-Api POST "$Auth/refresh/" @{ refresh = $pharma.Refresh }).Body.access

if (-not $donor.New) { Write-Host "Donnees deja presentes : seuls les comptes ont ete verifies."; exit 0 }

Write-Host "Medicaments et equipements..."
$exp = { param($d) (Get-Date).AddDays($d).ToString("yyyy-MM-dd") }
$meds = @(
    @{ f = @{ name = "Doliprane"; dci = "Paracetamol"; dosage = "1000 mg"; form = "COMPRIME"; quantity = "2"; lot_number = "DL2291"; expiry_date = (& $exp 420) }; color = "#0E9A94"; validate = $true; rx = $false },
    @{ f = @{ name = "Augmentin"; dci = "Amoxicilline acide clavulanique"; dosage = "1 g"; form = "SACHET"; quantity = "1"; lot_number = "AUG-77"; expiry_date = (& $exp 300) }; color = "#0B3A6B"; validate = $true; rx = $true },
    @{ f = @{ name = "Ventoline"; dci = "Salbutamol"; dosage = "100 ug"; form = "SPRAY"; quantity = "1"; lot_number = "VT-5530"; expiry_date = (& $exp 150) }; color = "#1F6FB2"; validate = $false; rx = $false }
)
$checks = @{ amm_tunisie = $true; emballage_intact = $true; peremption_conforme = $true; hors_listes_exclues = $true }
foreach ($m in $meds) {
    $fields = $m.f + @{ packaging_intact = "true"; requires_cold_chain = "false"; governorate = "Sfax"; donor_attestation = "true" }
    $photo = New-Photo "$($m.f.name)`n$($m.f.dosage)" $m.color
    $r = Invoke-Upload "$Med/" $fields $photo $donor.Access
    Remove-Item $photo
    if ($m.validate) {
        Invoke-Api POST "$Med/$($r.Body.medication.id)/validate/" @{ checks = $checks; requires_prescription = $m.rx; note = "Boite conforme" } $pharma.Access | Out-Null
    }
    Write-Host "  $($m.f.name) : $(if ($m.validate) { 'VALIDE' } else { 'SOUMIS (a verifier)' })"
}
$equip = @(
    @{ title = "Fauteuil roulant pliable"; category = "FAUTEUIL_ROULANT"; condition = "TRES_BON"; governorate = "Sfax"; description = "Largeur d'assise 45 cm, freins OK."; color = "#0B7E79" },
    @{ title = "Deambulateur 4 roues"; category = "DEAMBULATEUR"; condition = "BON"; governorate = "Sfax"; description = "Avec siege et panier."; color = "#5A6B80" }
)
foreach ($e in $equip) {
    $photo = New-Photo $e.title $e.color
    $fields = @{ title = $e.title; category = $e.category; condition = $e.condition; governorate = $e.governorate; description = $e.description; donor_attestation = "true" }
    Invoke-Upload "$Eq/" $fields $photo $donor.Access | Out-Null
    Remove-Item $photo
    Write-Host "  $($e.title) : DISPONIBLE"
}
Write-Host "`nDonnees de demonstration creees." -ForegroundColor Green
