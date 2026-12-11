# KantanOS: signs Windows out when the whole-desktop window is closed.
# Windows (not Server) keeps one session per person, and a session shown as a whole desktop can't
# later show single program windows (the next program waits forever before any window shows), nor
# the other way round (the desktop stays black). So KantanOS signs out the single-program session
# before it opens the desktop (windows-vm), and this task signs the desktop session out when its
# connection closes: a session with the Windows desktop (explorer.exe) and no single-program
# shell (rdpshell.exe). Single program windows stay signed in, so their programs keep running
# and come back on the next connection.
# Run at setup (firstlogon.ps1) and before every scan, so Windows set up earlier gets it too.
$task = 'KantanOS sign out the closed desktop'
$version = 'KantanOS 7'
$old = Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
if (-not $old -or $old.Description -ne $version) {
    $check = @'
Start-Sleep -Seconds 1
$me = (Get-Process -Id $PID).SessionId
$desk = @(Get-Process explorer -ErrorAction SilentlyContinue | Where-Object SessionId -eq $me).Count
$single = @(Get-Process rdpshell -ErrorAction SilentlyContinue | Where-Object SessionId -eq $me).Count
$log = 'C:\kantanos\signout.log'
if ((Get-Item $log -ErrorAction SilentlyContinue).Length -gt 65536) { Remove-Item $log }
Add-Content $log ('{0} session {1} closed: desktop {2}, single programs {3}' -f (Get-Date -Format s), $me, $desk, $single)
if ($desk -and -not $single) {
    $said = cmd /c "logoff $me 2>&1"
    Add-Content $log ('  signing out session {0}: exit {1} {2}' -f $me, $LASTEXITCODE, ($said -join ' '))
}
'@
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($check))
    $class = Get-CimClass -Namespace Root/Microsoft/Windows/TaskScheduler -ClassName MSFT_TaskSessionStateChangeTrigger
    $trigger = New-CimInstance -CimClass $class -ClientOnly
    $trigger.StateChange = 4          # a remote connection closed
    $trigger.UserId = "$env:USERDOMAIN\$env:USERNAME"
    $action = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -WindowStyle Hidden -EncodedCommand $enc"
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
    New-Item -ItemType Directory -Force C:\kantanos | Out-Null
    Register-ScheduledTask -TaskName $task -Description $version -Trigger $trigger -Action $action -Settings $settings -Force | Out-Null
}
