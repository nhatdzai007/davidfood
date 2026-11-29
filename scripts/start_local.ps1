$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$env:PYTHONUTF8 = '1'
$portableData = Join-Path $projectRoot '.runtime\mysql-data'
if (Test-Path -LiteralPath $portableData) {
    $listener = Get-NetTCPConnection -LocalPort 3307 -State Listen -ErrorAction SilentlyContinue
    if (-not $listener) {
        $mysqlExecutable = (Get-Command mysqld.exe -ErrorAction Stop).Source
        $dataArgument = '--datadir=' + $portableData.Replace('\', '/')
        $logArgument = '--log-error=' + (Join-Path $projectRoot '.runtime\mysql.log').Replace('\', '/')
        Start-Process -FilePath $mysqlExecutable -ArgumentList '--no-defaults', $dataArgument, '--port=3307', '--bind-address=127.0.0.1', '--mysqlx=0', $logArgument -WindowStyle Hidden
    }
}
& (Join-Path $projectRoot '.venv\Scripts\python.exe') manage.py runserver 127.0.0.1:8000
