# Build the DavidFood Android app from the command line (Android Studio: just press Run instead).
#   powershell -ExecutionPolicy Bypass -File android\build.ps1                       # debug APK
#   powershell -ExecutionPolicy Bypass -File android\build.ps1 -Release              # signed release APK + AAB
#   powershell -ExecutionPolicy Bypass -File android\build.ps1 -Release -ServerUrl https://example.com/
# gradlew.bat cannot start from a folder whose name has Vietnamese letters ("do an"), because Windows passes
# the path to Java in the ANSI code page. This script runs the same Gradle wrapper with a relative path instead.
param([switch]$Release, [string]$ServerUrl)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

if (-not $env:JAVA_HOME -or -not (Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe'))) {
    $env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
}
$java = Join-Path $env:JAVA_HOME 'bin\java.exe'
if (-not (Test-Path $java)) { throw 'Khong tim thay Java. Cai Android Studio hoac dat bien JAVA_HOME.' }
# Java tools print warnings on stderr; PowerShell 5.1 would treat them as fatal. Exit codes decide instead.
$ErrorActionPreference = 'Continue'

if ($Release -and -not (Test-Path 'keystore.properties')) {
    # First release build: create a private signing key. Keep keystore\ and keystore.properties safe:
    # every later update of the app must be signed with the same key.
    New-Item -ItemType Directory -Force 'keystore' | Out-Null
    $password = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
    & (Join-Path $env:JAVA_HOME 'bin\keytool.exe') -genkeypair -keystore 'keystore\davidfood-release.jks' -alias davidfood `
        -keyalg RSA -keysize 2048 -validity 10000 -storepass $password -keypass $password `
        -dname 'CN=DavidFood, OU=Do an, O=DavidFood, L=Ha Noi, C=VN' -storetype PKCS12
    if ($LASTEXITCODE -ne 0) { throw 'Tao khoa ky that bai.' }
    "storeFile=keystore/davidfood-release.jks`nstorePassword=$password`nkeyAlias=davidfood`nkeyPassword=$password`n" |
        Set-Content -Encoding ascii 'keystore.properties'
    Write-Host 'Da tao khoa ky android\keystore\davidfood-release.jks (mat khau trong android\keystore.properties). Hay sao luu ca hai.' -ForegroundColor Yellow
}

$tasks = @(if ($Release) { 'assembleRelease'; 'bundleRelease' } else { 'assembleDebug' })
$gradleArgs = @($tasks) + @('--console=plain')
if ($ServerUrl) { $gradleArgs += "-Pdavidfood.serverUrl=$ServerUrl" }
& $java -classpath 'gradle\wrapper\gradle-wrapper.jar' org.gradle.wrapper.GradleWrapperMain @gradleArgs
$buildExit = $LASTEXITCODE
# Give the memory back (the emulator and the demo server need it); the next build starts a fresh daemon.
& $java -classpath 'gradle\wrapper\gradle-wrapper.jar' org.gradle.wrapper.GradleWrapperMain --stop | Out-Null
if ($buildExit -ne 0) { throw 'Build that bai.' }

$outputs = @(if ($Release) { 'app\build\outputs\apk\release\app-release.apk', 'app\build\outputs\bundle\release\app-release.aab' } else { 'app\build\outputs\apk\debug\app-debug.apk' })
foreach ($file in $outputs) { if (Test-Path $file) { Write-Host ("Xong: android\" + $file) -ForegroundColor Green } }
$releaseApk = 'app\build\outputs\apk\release\app-release.apk'
if ($Release -and (Test-Path $releaseApk)) {
    # The website offers this copy for download at /ung-dung/ (apps/core/mobile.py).
    New-Item -ItemType Directory -Force 'dist' | Out-Null
    Copy-Item $releaseApk 'dist\DavidFood.apk' -Force
    Write-Host 'Website se phat ban cai nay tai /ung-dung/ (android\dist\DavidFood.apk).' -ForegroundColor Green
}
