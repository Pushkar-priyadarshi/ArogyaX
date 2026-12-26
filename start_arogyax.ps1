# Starts local MySQL 8.4 (if not already listening) and the ArogyaX Waitress server.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$mysqlExe = "C:\Users\priya\mysql\mysql-8.4.13.1-winx64\bin\mysqld.exe"
$mysqlIni = "C:\Users\priya\mysql\my.ini"

$portOpen = (Test-NetConnection -ComputerName 127.0.0.1 -Port 3306 -WarningAction SilentlyContinue).TcpTestSucceeded
if (-not $portOpen) {
    if (-not (Test-Path $mysqlExe)) {
        throw "MySQL binary not found at $mysqlExe"
    }
    Write-Host "Starting MySQL 8.4 on 127.0.0.1:3306..."
    Start-Process -FilePath $mysqlExe -ArgumentList "--defaults-file=`"$mysqlIni`"" -WindowStyle Minimized
    Start-Sleep -Seconds 3
}

Set-Location (Join-Path $root "backend")
& (Join-Path $root ".venv\Scripts\python.exe") wsgi.py
