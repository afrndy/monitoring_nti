# Daftarkan aplikasi agar otomatis jalan saat user login Windows.
# Jalankan sekali: powershell -ExecutionPolicy Bypass -File install_autostart.ps1
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$action = New-ScheduledTaskAction -Execute "$dir\.venv\Scripts\pythonw.exe" -Argument "run.py" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "Pencatatan Suhu DC" -Action $action -Trigger $trigger -Settings $settings -Force
Write-Host "Terdaftar. Hapus dengan: Unregister-ScheduledTask -TaskName 'Pencatatan Suhu DC'"
