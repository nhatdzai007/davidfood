<#
Public demo link from this Windows PC through a Cloudflare Quick Tunnel (no account needed).
  powershell -ExecutionPolicy Bypass -File scripts\demo_public.ps1             # server + tunnel, prints the https link
  powershell -ExecutionPolicy Bypass -File scripts\demo_public.ps1 -NoTunnel   # local check only (http://127.0.0.1:Port)
  powershell -ExecutionPolicy Bypass -File scripts\demo_public.ps1 -Domain davidfood.food   # fixed address on your domain
The -Domain mode needs the domain on a (free) Cloudflare account and, once: cloudflared tunnel login; the script then
creates the named tunnel and its DNS record by itself. The site is up while this PC and this script are running.
Ctrl+C stops the server and the tunnel. Environment variables are set for this run only and restored afterwards.

Messages are Vietnamese without diacritics on purpose: Windows PowerShell 5.1 reads a BOM-less .ps1 as ANSI, so
accented text would be garbled (or break parsing) on many machines.

Server choice: Django runserver (--noreload, threaded) with DEBUG=False; WhiteNoise serves /static/, SERVE_MEDIA
serves /media/. gunicorn does not run on Windows, and waitress (3.0.x, channel.py handle_write/write_soon) holds a
running response in its out-buffer until it reaches send_bytes (18000 bytes), so the small SSE events of the chat
would arrive all at once at the end. runserver (wsgiref) writes and flushes every chunk straight to the socket.
#>
param(
    [int]$Port = 8090,
    [switch]$NoTunnel,          # only start the server (local check over plain http, cookies not marked Secure)
    [string]$Domain = '',       # your own domain on Cloudflare (e.g. davidfood.food): fixed address through a named tunnel
    [string]$TunnelName = 'davidfood',
    [string]$Cloudflared = ''   # path to cloudflared.exe if it is somewhere else
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$runtime = Join-Path $root '.runtime'
New-Item -ItemType Directory -Force -Path $runtime | Out-Null

function Say($text, $color = 'Gray') { Write-Host $text -ForegroundColor $color }

function Read-DotEnv($name) {
    # Value of NAME in .env ('' if missing), parsed like python-dotenv: last line wins, optional 'export ',
    # quoted values kept whole, ' # comment' after an unquoted value dropped. Only used to decide, never printed.
    $file = Join-Path $root '.env'
    if (-not (Test-Path -LiteralPath $file)) { return '' }
    $value = ''
    foreach ($line in [IO.File]::ReadAllLines($file)) {
        if ($line -notmatch ('^\s*(?:export\s+)?' + [regex]::Escape($name) + '\s*=\s*(.*)$')) { continue }
        $raw = $Matches[1]
        if ($raw -match '^"([^"]*)"' -or $raw -match "^'([^']*)'") { $value = $Matches[1] }
        else { $value = ($raw -replace '\s+#.*$', '').Trim() }
    }
    return $value
}

function Test-RealApiKey($key) {
    # Placeholders such as 'replace-with-your-anthropic-api-key' must not switch the public chat to the paid API.
    if (-not $key -or $key.Length -lt 20) { return $false }
    foreach ($prefix in 'replace-with', 'your-', 'sk-ant-xxx', 'changeme', 'change-me') {
        if ($key.ToLower().StartsWith($prefix)) { return $false }
    }
    return $true
}

function Test-RealSecret($key) {
    # Same rule as config/env.py insecure_secret_key: >= 40 chars, no placeholder prefix, >= 10 distinct chars.
    if (-not $key -or $key.Length -lt 40) { return $false }
    foreach ($prefix in 'replace-with', 'django-insecure', 'change-me', 'changeme', 'your-secret') {
        if ($key.ToLower().StartsWith($prefix)) { return $false }
    }
    return (($key.ToCharArray() | Sort-Object -Unique).Count -ge 10)
}

function Read-Shared($path) {
    # Reads a log file another process is still writing.
    if (-not (Test-Path -LiteralPath $path)) { return '' }
    $stream = [IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
    try { return (New-Object IO.StreamReader($stream)).ReadToEnd() } finally { $stream.Dispose() }
}

function Show-Tail($path, $lines = 15) {
    $text = Read-Shared $path
    if ($text) { ($text -split "`r?`n" | Select-Object -Last $lines) | ForEach-Object { Say "    $_" 'DarkGray' } }
}

function Invoke-Manage {
    # Native stderr must not become a terminating error in PowerShell 5.1.
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { & $python manage.py @args | Out-Host; return $LASTEXITCODE } finally { $ErrorActionPreference = $old }
}

function Find-Cloudflared {
    if ($Cloudflared) { if (Test-Path -LiteralPath $Cloudflared) { return $Cloudflared }; throw "Khong tim thay $Cloudflared" }
    $local = Join-Path $runtime 'cloudflared\cloudflared.exe'
    if (Test-Path -LiteralPath $local) { return $local }
    $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    Say 'Chua co cloudflared. Dang tai ban chinh thuc tu GitHub cua Cloudflare...' 'Yellow'
    New-Item -ItemType Directory -Force -Path (Split-Path $local) | Out-Null
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 -OutFile $local `
        -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe'
    $sig = Get-AuthenticodeSignature -LiteralPath $local
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Cloudflare') {
        Remove-Item -LiteralPath $local -Force
        throw 'File tai ve khong co chu ky so hop le cua Cloudflare. Hay cai bang: winget install --id Cloudflare.cloudflared -e'
    }
    return $local
}

# ---------------------------------------------------------------- checks before anything starts
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Say "Cong $Port dang duoc chuong trinh khac su dung. Chay lai voi -Port <cong khac>, VD -Port 8091." 'Red'; exit 1
}
if (-not (Test-Path -LiteralPath $python)) { Say 'Khong thay .venv\Scripts\python.exe. Hay cai moi truong theo README.' 'Red'; exit 1 }

# ---------------------------------------------------------------- settings for this run only
$secret = Read-DotEnv 'SECRET_KEY'
if (-not (Test-RealSecret $secret)) {
    # Stored so login sessions survive restarts of the demo.
    $secretFile = Join-Path $runtime 'demo_secret.txt'
    $secret = if (Test-Path -LiteralPath $secretFile) { [IO.File]::ReadAllText($secretFile).Trim() } else { '' }
    if (-not (Test-RealSecret $secret)) {
        $bytes = New-Object byte[] 48
        [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        $secret = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
        [IO.File]::WriteAllText($secretFile, $secret, (New-Object Text.UTF8Encoding($false)))
    }
}
# Same precedence as settings (load_dotenv(override=False)): a process variable wins over .env.
$apiKey = if ($env:ANTHROPIC_API_KEY) { $env:ANTHROPIC_API_KEY } else { Read-DotEnv 'ANTHROPIC_API_KEY' }
$hasApiKey = Test-RealApiKey $apiKey
$apiKeyNote = if ($hasApiKey) { '(Claude API, co tinh phi)' }
    elseif ($apiKey) { '(ANTHROPIC_API_KEY la gia tri mau/khong hop le nen dung kich ban mien phi)' }
    else { '(kich ban mien phi; them ANTHROPIC_API_KEY vao .env de dung AI)' }
$demoEnv = [ordered]@{
    DEBUG = 'False'; SECRET_KEY = $secret
    ALLOWED_HOSTS = $(if ($Domain) { "127.0.0.1,localhost,$Domain,www.$Domain" } else { '127.0.0.1,localhost,.trycloudflare.com' })
    CSRF_TRUSTED_ORIGINS = $(if ($Domain) { "https://$Domain,https://www.$Domain" } else { 'https://*.trycloudflare.com' })
    # cloudflared always sets X-Forwarded-Proto and appends the visitor IP to X-Forwarded-For: one trusted proxy.
    BEHIND_PROXY = 'True'; NUM_PROXIES = '1'; USE_X_FORWARDED_HOST = 'False'
    HTTPS = $(if ($NoTunnel) { 'False' } else { 'True' })   # the tunnel is https; a local http check needs plain cookies
    # On the real domain every http:// visit is sent to https:// (same effect as Cloudflare's "Always Use HTTPS").
    SECURE_SSL_REDIRECT = $(if ($Domain) { 'True' } else { 'False' }); SECURE_HSTS_SECONDS = '0'
    SERVE_MEDIA = 'True'
    # Never 'local': claude-server runs on a personal Claude login, which must not answer the public.
    # The paid Claude API (ANTHROPIC_API_KEY) is the right backend for visitors; without a key the free rules answer.
    CHAT_BACKEND = $(if ($hasApiKey) { 'claude' } else { 'rules' }); ALLOW_LOCAL_LLM_PUBLIC = 'False'
    PYTHONUTF8 = '1'; PYTHONUNBUFFERED = '1'
}
$savedEnv = @{}
foreach ($name in $demoEnv.Keys) {
    $savedEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    [Environment]::SetEnvironmentVariable($name, $demoEnv[$name], 'Process')
}

$server = $null; $tunnel = $null
$serverOut = Join-Path $runtime 'demo-server.log'; $serverErr = Join-Path $runtime 'demo-server-error.log'
$tunnelOut = Join-Path $runtime 'demo-tunnel.log'; $tunnelErr = Join-Path $runtime 'demo-tunnel-error.log'
$exitCode = 0
Push-Location -LiteralPath $root   # restored in finally, also when the script runs inside the user's own session
try {
    # Portable MySQL of this project (port 3307), only when .env points there and it is not running yet.
    $dbPort = if ($env:DB_PORT) { $env:DB_PORT } else { Read-DotEnv 'DB_PORT' }
    $portableData = Join-Path $runtime 'mysql-data'
    if ($dbPort -eq '3307' -and (Test-Path -LiteralPath $portableData) -and
        -not (Get-NetTCPConnection -LocalPort 3307 -State Listen -ErrorAction SilentlyContinue)) {
        Say 'Dang bat MySQL rieng cua du an (cong 3307)...'
        $mysqld = (Get-Command mysqld.exe -ErrorAction Stop).Source
        # PowerShell 5.1 joins -ArgumentList items with spaces without quoting: paths with spaces need their own quotes.
        $mysqlLog = Join-Path $runtime 'mysql.log'
        Start-Process -FilePath $mysqld -WindowStyle Hidden -ArgumentList '--no-defaults',
            ('"--datadir=' + $portableData.Replace('\', '/') + '"'), '--port=3307', '--bind-address=127.0.0.1', '--mysqlx=0',
            ('"--log-error=' + $mysqlLog.Replace('\', '/') + '"')
        $up = $false
        for ($i = 0; $i -lt 20 -and -not $up; $i++) {
            Start-Sleep -Seconds 1
            $up = [bool](Get-NetTCPConnection -LocalPort 3307 -State Listen -ErrorAction SilentlyContinue)
        }
        if (-not $up) { Say 'MySQL rieng khong khoi dong duoc. Cuoi file mysql.log:' 'Red'; Show-Tail $mysqlLog }
    }

    Say "Tro ly tu van tren link cong khai: $($demoEnv.CHAT_BACKEND) $apiKeyNote" 'Cyan'
    Say 'Dang gom file tinh (collectstatic)...'
    if ((Invoke-Manage collectstatic --noinput -v 0) -ne 0) { throw 'collectstatic that bai, xem loi o tren.' }

    # Seeded accounts share the public password from README: warn before the site goes public.
    # One line, single quotes only: survives PowerShell 5.1 argument quoting (stdin would get a BOM).
    $check = "from django.contrib.auth import get_user_model; " +
        "emails = [r + '@davidfood.local' for r in ('admin', 'restaurant', 'chef', 'shipper', 'customer')]; " +
        "print('WEAK=' + ','.join(u.email for u in get_user_model().objects.filter(email__in=emails, is_active=True) " +
        "if u.check_password('Demo@123456')))"
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    $result = (& $python manage.py shell --no-imports -c $check 2>&1 | Out-String)
    $ErrorActionPreference = $old
    if ($result -match 'WEAK=(\S*)') {
        if ($Matches[1]) {
            Say "CANH BAO: cac tai khoan nay van dung mat khau demo cong khai: $($Matches[1])" 'Yellow'
            Say '  Ai co link cung dang nhap duoc. Doi mat khau (Tai khoan > Doi mat khau) neu chia se link rong rai.' 'Yellow'
        }
    } else {
        Say 'CANH BAO: khong ket noi duoc database (MySQL da bat chua?). Website se bao loi khi mo trang.' 'Yellow'
    }

    Say "Dang khoi dong website tai http://127.0.0.1:$Port ..."
    $server = Start-Process -FilePath $python -ArgumentList 'manage.py', 'runserver', "127.0.0.1:$Port", '--noreload' `
        -WorkingDirectory $root -NoNewWindow -PassThru -RedirectStandardOutput $serverOut -RedirectStandardError $serverErr
    $ready = $false
    for ($i = 0; $i -lt 60 -and -not $ready; $i++) {
        if ($server.HasExited) { Say 'Website dung ngay khi khoi dong. Log loi:' 'Red'; Show-Tail $serverErr; throw 'Khong chay duoc website.' }
        try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 -Headers @{ 'X-Forwarded-Proto' = 'https' } "http://127.0.0.1:$Port/" | Out-Null; $ready = $true }
        catch { if ($_.Exception.Response) { $ready = $true } else { Start-Sleep -Seconds 1 } }
    }
    if (-not $ready) { Show-Tail $serverErr; throw 'Website khong phan hoi sau 60 giay.' }
    Say "Website da chay. Log: $serverErr" 'Green'

    if ($NoTunnel) {
        Say ''
        Say "  Chi chay tren may nay (khong mo tunnel): http://127.0.0.1:$Port" 'Green'
        Say '  Nhan Ctrl+C de dung.'
        while (-not $server.HasExited) { Start-Sleep -Seconds 1 }
        Say 'Website da dung.' 'Yellow'; Show-Tail $serverErr
        return
    }

    $cf = Find-Cloudflared
    Remove-Item -LiteralPath $tunnelErr, $tunnelOut -Force -ErrorAction SilentlyContinue
    $url = $null
    if ($Domain) {
        # Named tunnel on the user's own domain: same address every run.
        if (-not (Test-Path -LiteralPath (Join-Path $env:USERPROFILE '.cloudflared\cert.pem'))) {
            throw "Chua dang nhap Cloudflare. Chay mot lan: `"$cf`" tunnel login  (chon ten mien $Domain trong trinh duyet), roi chay lai."
        }
        $ErrorActionPreference = 'Continue'
        $exists = (& $cf tunnel list 2>$null | Out-String) -match ('(?m)\s' + [regex]::Escape($TunnelName) + '\s')
        if (-not $exists) { Say "Dang tao tunnel '$TunnelName'..."; & $cf tunnel create $TunnelName 2>&1 | Out-Null }
        foreach ($name in @($Domain, "www.$Domain")) { & $cf tunnel route dns --overwrite-dns $TunnelName $name 2>&1 | Out-Null }
        $ErrorActionPreference = 'Stop'
        Say "Dang mo tunnel '$TunnelName' cho https://$Domain ..."
        $tunnel = Start-Process -FilePath $cf -ArgumentList 'tunnel', '--no-autoupdate', 'run', '--url', "http://127.0.0.1:$Port", $TunnelName `
            -NoNewWindow -PassThru -RedirectStandardOutput $tunnelOut -RedirectStandardError $tunnelErr
        for ($i = 0; $i -lt 60 -and -not $url; $i++) {
            if ($tunnel.HasExited) { break }
            if (((Read-Shared $tunnelErr) + (Read-Shared $tunnelOut)) -match 'Registered tunnel connection') { $url = "https://$Domain" } else { Start-Sleep -Seconds 1 }
        }
    } else {
        Say 'Dang mo Cloudflare Quick Tunnel...'
        $tunnel = Start-Process -FilePath $cf -ArgumentList 'tunnel', '--url', "http://127.0.0.1:$Port", '--no-autoupdate' `
            -NoNewWindow -PassThru -RedirectStandardOutput $tunnelOut -RedirectStandardError $tunnelErr
        for ($i = 0; $i -lt 90 -and -not $url; $i++) {
            if ($tunnel.HasExited) { break }
            $log = (Read-Shared $tunnelErr) + (Read-Shared $tunnelOut)
            $match = [regex]::Match($log, 'https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com')
            if ($match.Success) { $url = $match.Value } else { Start-Sleep -Seconds 1 }
        }
    }
    if (-not $url) { Say 'Khong lay duoc link tunnel. Log cloudflared:' 'Red'; Show-Tail $tunnelErr 25; throw 'Mo tunnel that bai (mang chan Cloudflare?).' }
    try { Set-Clipboard -Value $url } catch { }

    $bar = '=' * ($url.Length + 8)
    Say ''
    Say $bar 'Green'
    Say '    LINK DEMO CONG KHAI (da copy vao clipboard):' 'Green'
    Say ''
    Say "    $url" 'Yellow'
    Say ''
    Say $bar 'Green'
    Say '  - Mo duoc tren moi dien thoai/may tinh khi may nay con chay. GPS dung duoc vi link la https.'
    Say "  - App Android: mo $url/ung-dung/ tren dien thoai (hoac quet ma QR o trang do tren may tinh) de tai APK va bam 'Mo trong app'."
    if ($Domain) { Say '  - Dia chi co dinh tren ten mien cua ban; web chay khi may nay va cua so nay con mo.' }
    else { Say '  - Link moi lan chay mot khac. Neu chua mo duoc, doi 10-30 giay roi tai lai trang.' }
    Say '  - Nhan Ctrl+C de dung ca website va tunnel.'
    Say ''
    while (-not $server.HasExited -and -not $tunnel.HasExited) { Start-Sleep -Seconds 1 }
    if ($server.HasExited) { Say 'Website da dung bat ngo. Log loi:' 'Red'; Show-Tail $serverErr }
    if ($tunnel.HasExited) { Say 'Tunnel da dung bat ngo (mat mang?). Log:' 'Red'; Show-Tail $tunnelErr }
}
catch {
    Say $_.Exception.Message 'Red'; $exitCode = 1
}
finally {
    foreach ($proc in @($tunnel, $server)) {
        if ($proc -and -not $proc.HasExited) { try { Stop-Process -Id $proc.Id -Force -ErrorAction Stop } catch { } }
    }
    foreach ($name in $savedEnv.Keys) { [Environment]::SetEnvironmentVariable($name, $savedEnv[$name], 'Process') }
    Pop-Location
    if ($tunnel) { Say 'Da dung website va tunnel.' 'Cyan' } elseif ($server) { Say 'Da dung website.' 'Cyan' }
}
exit $exitCode
