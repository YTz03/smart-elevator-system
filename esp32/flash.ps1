<#
.SYNOPSIS
    One-command uploader for Smart Elevator ESP32-C6 MicroPython firmware.
.EXAMPLE
    .\esp32\flash.ps1
    .\esp32\flash.ps1 -Port COM3
#>
param(
    [string]$Port = ""
)

$ErrorActionPreference = "Stop"

if (-not $Port) {
    $dev = Get-PnpDevice -Class Ports -Status OK -ErrorAction SilentlyContinue |
        Where-Object { $_.InstanceId -like "*VID_303A*" } |
        Select-Object -First 1
    if ($dev -and $dev.FriendlyName -match "\((COM\d+)\)") {
        $Port = $Matches[1]
        Write-Host "Auto-detected ESP32 on $Port ($($dev.FriendlyName))"
    } else {
        Write-Error "Could not auto-detect an ESP32 COM port. Plug in your ESP32 via USB or pass -Port COM3."
        exit 1
    }
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$serial = New-Object System.IO.Ports.SerialPort $Port, 115200, None, 8, one
$serial.ReadTimeout = 1000
$serial.DtrEnable = $false
$serial.RtsEnable = $false

function Send-Raw($code) {
    $serial.Write($code + [char]4)
    Start-Sleep -Milliseconds 500
    return $serial.ReadExisting()
}

try {
    $serial.Open()
    Start-Sleep -Milliseconds 1200
    $serial.Write([char]3); Start-Sleep -Milliseconds 200
    $serial.Write([char]3); Start-Sleep -Milliseconds 200
    $null = $serial.ReadExisting()
    $serial.Write([char]1); Start-Sleep -Milliseconds 400
    $null = $serial.ReadExisting()

    Write-Host "Cleaning old files on $Port (keeping boot.py)..."
    $null = Send-Raw "import os`nfor f in os.listdir():`n if f != 'boot.py':`n  try: os.remove(f)`n  except: pass"

    foreach ($name in @("smart_dd.py", "main.py")) {
        $filePath = Join-Path $scriptDir $name
        $bytes = [IO.File]::ReadAllBytes($filePath)
        $b64 = [Convert]::ToBase64String($bytes)
        $null = Send-Raw "f = open('$name', 'wb')"
        $chunkSize = 400
        for ($i = 0; $i -lt $b64.Length; $i += $chunkSize) {
            $chunk = $b64.Substring($i, [Math]::Min($chunkSize, $b64.Length - $i))
            $null = Send-Raw "import binascii; f.write(binascii.a2b_base64('$chunk'))"
        }
        $null = Send-Raw "f.close()"
        Write-Host "Uploaded $name ($($bytes.Length) bytes)"
    }

    $serial.Write([char]2); Start-Sleep -Milliseconds 300
    $serial.Write([char]4); Start-Sleep -Milliseconds 3000
    Write-Host "`n--- ESP32 Boot Output ---"
    Write-Host $serial.ReadExisting()
} finally {
    if ($serial.IsOpen) { $serial.Close() }
}
