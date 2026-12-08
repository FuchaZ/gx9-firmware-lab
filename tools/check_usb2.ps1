$ErrorActionPreference = 'Continue'

Write-Output "=== A. PRESENT-ONLY: 04DA devices currently connected ==="
$p = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like "*04DA*" }
if ($p) {
    $p | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 250
} else {
    Write-Output "  (NO 04DA device currently present)"
}

Write-Output "=== B. Problem code for each 04DA device ==="
$all = Get-PnpDevice | Where-Object { $_.InstanceId -like "*04DA*" }
foreach ($d in $all) {
    $code = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_ProblemCode' -ErrorAction SilentlyContinue).Data
    $desc = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_ProblemDescription' -ErrorAction SilentlyContinue).Data
    Write-Output ("  {0}" -f $d.FriendlyName)
    Write-Output ("     InstanceId : {0}" -f $d.InstanceId)
    Write-Output ("     Status     : {0}" -f $d.Status)
    Write-Output ("     ProblemCode: {0}" -f $code)
    Write-Output ("     ProblemDesc: {0}" -f $desc)
    Write-Output ""
}

Write-Output "=== C. Last arrival / removal time for 2370 ==="
$svc = Get-PnpDevice | Where-Object { $_.InstanceId -like "*PID_2370*" }
foreach ($d in $svc) {
    foreach ($k in @('DEVPKEY_Device_LastArrivalDate','DEVPKEY_Device_LastRemovalDate')) {
        $v = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName $k -ErrorAction SilentlyContinue).Data
        Write-Output ("  {0} = {1}" -f $k, $v)
    }
}
