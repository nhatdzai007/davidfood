# Run the DavidFood website for the Android app (emulator or phone plugged in by USB).
#   powershell -ExecutionPolicy Bypass -File scripts\start_android.ps1            # connect devices + start website
#   powershell -ExecutionPolicy Bypass -File scripts\start_android.ps1 -Install   # also install and open the debug app
#   powershell -ExecutionPolicy Bypass -File scripts\start_android.ps1 -NoServer  # website already running
# "adb reverse" makes http://localhost:8000 on the device reach this computer, so GPS works in the app
# (browsers only allow location on https or localhost). Run it again after restarting the emulator.
param([switch]$Install, [switch]$NoServer)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot

$adb = $null
foreach ($sdk in @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, "$env:LOCALAPPDATA\Android\Sdk", 'C:\Android\Sdk')) {
    if ($sdk -and (Test-Path (Join-Path $sdk 'platform-tools\adb.exe'))) { $adb = Join-Path $sdk 'platform-tools\adb.exe'; break }
}
if (-not $adb) { $command = Get-Command adb.exe -ErrorAction SilentlyContinue; if ($command) { $adb = $command.Source } }

if ($adb) {
    $devices = @(& $adb devices | Select-String -Pattern "^(\S+)\s+device$" | ForEach-Object { $_.Matches[0].Groups[1].Value })
    if ($devices.Count -eq 0) {
        Write-Host 'Chua thay may ao/dien thoai nao. Mo may ao trong Android Studio (Device Manager) hoac cam dien thoai (bat USB debugging) roi chay lai.' -ForegroundColor Yellow
    }
    foreach ($device in $devices) {
        & $adb -s $device reverse tcp:8000 tcp:8000 | Out-Null
        Write-Host "Da noi cong 8000 cho $device (app mo http://localhost:8000/)." -ForegroundColor Green
        if ($Install) {
            $apk = Join-Path $projectRoot 'android\app\build\outputs\apk\debug\app-debug.apk'
            if (-not (Test-Path $apk)) { throw "Chua co $apk. Build truoc: powershell -ExecutionPolicy Bypass -File android\build.ps1" }
            Push-Location (Split-Path $apk)   # adb gets a relative path: the project folder name has Vietnamese letters
            try { & $adb -s $device install -r 'app-debug.apk' } finally { Pop-Location }
            & $adb -s $device shell am start -n vn.davidfood.app/.MainActivity | Out-Null
        }
    }
} else {
    Write-Host 'Khong tim thay adb (Android SDK). App tren may ao van mo duoc qua http://10.0.2.2:8000/ nhung khong co GPS.' -ForegroundColor Yellow
}

# 10.0.2.2 is how the emulator reaches this computer when adb reverse is not used.
$env:ALLOWED_HOSTS = '127.0.0.1,localhost,testserver,10.0.2.2'
if (-not $NoServer) {
    & (Join-Path $PSScriptRoot 'start_local.ps1')
}
