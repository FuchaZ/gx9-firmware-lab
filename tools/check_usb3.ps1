$ErrorActionPreference = 'Continue'

Write-Output "=== A. ALL currently present USB devices (any vendor) ==="
$p = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like "USB*" }
if ($p) {
    $p | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 250
} else {
    Write-Output "  (none present)"
}

Write-Output "=== B. Count of present USB devices ==="
Write-Output ("  present = {0}" -f $p.Count)

Write-Output "=== C. USB controller / hub status ==="
$hubs = Get-PnpDevice -PresentOnly | Where-Object { $_.Class -in @('USB','USBController','HIDClass') }
if ($hubs) {
    $hubs | Select-Object Status, Class, FriendlyName | Format-Table -AutoSize | Out-String -Width 200
}

Write-Output "=== D. Any device with ProblemCode != 0 (currently present) ==="
$bad = Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' }
if ($bad) {
    foreach ($d in $bad) {
        $code = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_ProblemCode' -ErrorAction SilentlyContinue).Data
        Write-Output ("  [{0}] {1}  code={2}" -f $d.Status, $d.FriendlyName, $code)
    }
} else {
    Write-Output "  (none - all present devices OK)"
}
