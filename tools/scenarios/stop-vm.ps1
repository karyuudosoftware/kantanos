# Stops the scenario test VM (only the QEMU this folder's run-vm.ps1 started).
$d = 'S:\Claude_App_Projects\kantanos-tiles\output\vm'
if (Test-Path "$d\qemu.pid") {
    $p = Get-Process -Id (Get-Content "$d\qemu.pid") -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -like 'qemu*') { Stop-Process -Id $p.Id -Force; Start-Sleep 3; "stopped $($p.Id)" }
}
