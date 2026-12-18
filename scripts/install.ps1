param(
    [string]$Serial = '',
    [string]$Adb = 'adb',
    [string]$Zip = (Join-Path $PSScriptRoot '..\dist\NyaZygisk-v2.7-sunstone1-release.zip')
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Zip)) { throw "zip not found: $Zip" }
$adbArgs = @()
if ($Serial) { $adbArgs += @('-s', $Serial) }
& $Adb @adbArgs push $Zip /data/local/tmp/nya.zip
if ($LASTEXITCODE -ne 0) { throw "adb push failed" }
& $Adb @adbArgs shell "su -c '/data/adb/ksud module install /data/local/tmp/nya.zip'"
if ($LASTEXITCODE -ne 0) { throw "module install failed" }
Write-Output 'Installed. A reboot is recommended.'
