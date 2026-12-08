$ErrorActionPreference = 'Continue'

Write-Output "=== 1. Panasonic VID 04DA devices (all states) ==="
$pana = Get-PnpDevice | Where-Object { $_.InstanceId -like "*04DA*" }
if ($pana) {
    $pana | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 250
} else {
    Write-Output "  (none)"
}

Write-Output "=== 2. All USB devices (all states) ==="
$usb = Get-PnpDevice | Where-Object { $_.InstanceId -like "USB*" }
if ($usb) {
    $usb | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 250
} else {
    Write-Output "  (none)"
}

Write-Output "=== 3. Devices NOT in OK state ==="
$bad = Get-PnpDevice | Where-Object { $_.Status -ne 'OK' }
if ($bad) {
    $bad | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 250
} else {
    Write-Output "  (all devices OK)"
}

Write-Output "=== 4. Unknown / unrecognized devices ==="
$unk = Get-PnpDevice | Where-Object { $_.Class -eq 'Unknown' -or $_.FriendlyName -like '*Unknown*' }
if ($unk) {
    $unk | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 250
} else {
    Write-Output "  (none)"
}
