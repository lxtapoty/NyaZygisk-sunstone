param(
    [string]$Serial = 'cec322d21222',
    [string]$Adb = 'E:\adbputty\app\adb.exe',
    [string]$Zip = (Join-Path $PSScriptRoot '..\dist\NyaZygisk-v2.7-sunstone1-release.zip')
)
$ErrorActionPreference = 'Continue'
if (-not (Test-Path $Zip)) { Write-Error "zip not found: $Zip"; exit 1 }
& $Adb -s $Serial push $Zip /data/local/tmp/nya.zip
& $Adb -s $Serial shell "su -c '/data/adb/ksud module install /data/local/tmp/nya.zip'"
Write-Output "installed. Reboot recommended: adb -s $Serial reboot"
