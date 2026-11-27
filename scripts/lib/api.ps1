# Fonctions communes aux scripts de test (a inclure avec : . "$PSScriptRoot\lib\api.ps1")
# Fichier en ASCII volontairement (Windows PowerShell 5.1).

$script:failures = 0

function Read-DotEnv {
    $cfg = @{}
    Get-Content (Join-Path $PSScriptRoot "..\..\.env") | Where-Object { $_ -match '^\s*[^#].*=' } | ForEach-Object {
        $k, $v = $_ -split '=', 2; $cfg[$k.Trim()] = $v.Trim()
    }
    return $cfg
}

function ConvertFrom-Body($text) {
    if ($text) { return $text | ConvertFrom-Json } else { return $null }
}

# Appel JSON. Retourne @{ Status = 200; Body = objet }
function Invoke-Api($Method, $Url, $Body = $null, $Token = $null) {
    $headers = @{}
    if ($Token) { $headers["Authorization"] = "Bearer $Token" }
    $params = @{ Uri = $Url; Method = $Method; Headers = $headers; UseBasicParsing = $true }
    if ($null -ne $Body) {
        $params.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 6))
        $params.ContentType = "application/json; charset=utf-8"
    }
    try {
        $r = Invoke-WebRequest @params
        return @{ Status = [int]$r.StatusCode; Body = (ConvertFrom-Body ([Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()))) }
    } catch [System.Net.WebException] {
        $resp = $_.Exception.Response
        if (-not $resp) { throw }
        $reader = New-Object IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)
        return @{ Status = [int]$resp.StatusCode; Body = (ConvertFrom-Body $reader.ReadToEnd()) }
    }
}

# Envoi multipart (formulaire + photo) avec curl.exe, inclus dans Windows 10/11.
function Invoke-Upload($Url, [hashtable]$Fields, $PhotoPath, $Token) {
    $tmp = [IO.Path]::GetTempFileName()
    $cargs = @("-s", "-o", $tmp, "-w", "%{http_code}", "-X", "POST", "-H", "Authorization: Bearer $Token")
    foreach ($k in $Fields.Keys) { $cargs += @("-F", "$k=$($Fields[$k])") }
    if ($PhotoPath) { $cargs += @("-F", "photo=@$PhotoPath;type=image/jpeg") }
    $cargs += $Url
    $code = & curl.exe @cargs
    $text = [IO.File]::ReadAllText($tmp, [Text.Encoding]::UTF8)
    Remove-Item $tmp
    return @{ Status = [int]$code; Body = (ConvertFrom-Body $text) }
}

# Envoi multipart de plusieurs photos (champ "photos" repete).
function Invoke-UploadMany($Url, [hashtable]$Fields, [string[]]$Photos, $Token, $Method = "POST") {
    $tmp = [IO.Path]::GetTempFileName()
    $cargs = @("-s", "-o", $tmp, "-w", "%{http_code}", "-X", $Method, "-H", "Authorization: Bearer $Token")
    foreach ($k in $Fields.Keys) { $cargs += @("-F", "$k=$($Fields[$k])") }
    foreach ($p in $Photos) {
        $type = if ($p -like "*.jpg") { "image/jpeg" } else { "text/plain" }
        $cargs += @("-F", "photos=@$p;type=$type")
    }
    $cargs += $Url
    $code = & curl.exe @cargs
    $text = [IO.File]::ReadAllText($tmp, [Text.Encoding]::UTF8)
    Remove-Item $tmp
    return @{ Status = [int]$code; Body = (ConvertFrom-Body $text) }
}

function Expect($label, $actual, $expected) {
    if ($actual -eq $expected) { Write-Host "[OK]    $label" -ForegroundColor Green }
    else { Write-Host "[ECHEC] $label (attendu: $expected, obtenu: $actual)" -ForegroundColor Red; $script:failures++ }
}

function Get-Claims($jwt) {
    $part = $jwt.Split('.')[1].Replace('-', '+').Replace('_', '/')
    switch ($part.Length % 4) { 2 { $part += '==' } 3 { $part += '=' } }
    return [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($part)) | ConvertFrom-Json
}

# Image JPEG de test (une "boite" dessinee)
function New-TestPhoto($Path) {
    Add-Type -AssemblyName System.Drawing
    $bmp = New-Object Drawing.Bitmap 320, 200
    $g = [Drawing.Graphics]::FromImage($bmp)
    $g.Clear([Drawing.Color]::White)
    $g.FillRectangle([Drawing.Brushes]::Teal, 40, 40, 240, 120)
    $g.DrawString("MedShare test", (New-Object Drawing.Font "Arial", 16), [Drawing.Brushes]::White, 70, 85)
    $bmp.Save($Path, [Drawing.Imaging.ImageFormat]::Jpeg)
    $g.Dispose(); $bmp.Dispose()
}

function Exit-WithSummary($name) {
    if ($script:failures -eq 0) { Write-Host "`nTous les tests $name passent." -ForegroundColor Green; exit 0 }
    else { Write-Host "`n$($script:failures) test(s) en echec." -ForegroundColor Red; exit 1 }
}
