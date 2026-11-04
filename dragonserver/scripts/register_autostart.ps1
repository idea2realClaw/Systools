<#
.SYNOPSIS
    Register DragonServerBootGuard as a SYSTEM-level startup task (runs before logon).

.DESCRIPTION
    Creates a Task Scheduler task that fires at Windows boot, runs
    boot_guard.py --watch as SYSTEM, starts all 4 dragon services
    (Hub 3001 / FTP 21 / WebUI 8080 / Broadcast 80) and keeps reviving them.

    MUST be run from an ELEVATED (Run as Administrator) PowerShell.
    Windows PowerShell 5.1 compatible. ASCII only on purpose.

    The existing logon auto-start (Startup folder) stays in place as a fallback;
    boot_guard.py uses a Global\ mutex so only one watchdog runs at a time.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\register_autostart.ps1
.EXAMPLE
    .\register_autostart.ps1 -Status
.EXAMPLE
    .\register_autostart.ps1 -Stop
.EXAMPLE
    .\register_autostart.ps1 -Start
.EXAMPLE
    .\register_autostart.ps1 -Unregister
#>
[CmdletBinding()]
param(
    [switch]$Status,
    [switch]$Start,
    [switch]$Stop,
    [switch]$Unregister,
    [switch]$NoStart
)

$ErrorActionPreference = 'Stop'

$TaskName = 'DragonServerBootGuard'
$Python   = 'C:\Users\zhuxi\.workbuddy\binaries\python\versions\3.13.12\python.exe'
$Guard    = 'D:\Github\Systools\dragonserver\scripts\boot_guard.py'
$WorkDir  = Split-Path -Path $Guard -Parent
$StopMark = 'D:\tmp\dragonserver.stop'
$Descr    = 'DragonServer: start Hub(3001)/FTP(21)/WebUI(8080)/Broadcast(80) at boot and keep them alive.'
$Ports    = @(21, 80, 3001, 8080)

function Test-Elevated {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p  = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Assert-Elevated {
    if (-not (Test-Elevated)) {
        throw 'Elevated PowerShell required. Right-click PowerShell -> Run as Administrator.'
    }
}

function Get-TaskOrNull {
    return (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue)
}

# ---------- status ----------
if ($Status) {
    $t = Get-TaskOrNull
    if (-not $t) {
        Write-Host "NOT registered: $TaskName" -ForegroundColor Yellow
        return
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Host "Task      : $($t.TaskName)"
    Write-Host "State     : $($t.State)"
    Write-Host "Run as    : $($t.Principal.UserId)  LogonType=$($t.Principal.LogonType)  RunLevel=$($t.Principal.RunLevel)"
    Write-Host "Trigger   : $($t.Triggers[0].CimClass.CimClassName)  Enabled=$($t.Triggers[0].Enabled)"
    Write-Host "ExecLimit : $($t.Settings.ExecutionTimeLimit)"
    Write-Host "Last run  : $($info.LastRunTime)  Result=$($info.LastTaskResult)"
    Write-Host "Next run  : $($info.NextRunTime)"
    Write-Host ''
    Write-Host "Service check: python `"$Guard`" --status"
    return
}

Assert-Elevated

# ---------- unregister ----------
if ($Unregister) {
    $t = Get-TaskOrNull
    if ($t) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Unregistered: $TaskName" -ForegroundColor Green
        Write-Host 'Logon auto-start (Startup folder) is still active.'
    }
    else {
        Write-Host "Task not found: $TaskName" -ForegroundColor Yellow
    }
    return
}

# ---------- stop services (must disable the watchdog first) ----------
if ($Stop) {
    $t = Get-TaskOrNull
    if ($t) {
        Disable-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue | Out-Null
        Stop-ScheduledTask   -TaskName $TaskName -ErrorAction SilentlyContinue
        Write-Host "Task disabled and stopped: $TaskName"
    }
    # Prevent the logon-session watchdog from reviving the services.
    Set-Content -Path $StopMark -Value 'stopped by register_autostart.ps1 -Stop' -Encoding ASCII
    $procIds = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $Ports -contains $_.LocalPort } |
        Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $procIds) {
        try {
            Stop-Process -Id $procId -Force -ErrorAction Stop
            Write-Host "  stopped service PID $procId"
        }
        catch {
            Write-Host "  could not stop PID $procId : $_" -ForegroundColor Yellow
        }
    }
    Write-Host 'All 4 services stopped. Use -Start to bring them back.' -ForegroundColor Green
    return
}

# ---------- start an already registered task ----------
if ($Start) {
    if (-not (Get-TaskOrNull)) {
        throw "Task not registered yet: $TaskName. Run this script with no parameters first."
    }
    Remove-Item -Path $StopMark -Force -ErrorAction SilentlyContinue
    Enable-ScheduledTask -TaskName $TaskName | Out-Null
    Start-ScheduledTask  -TaskName $TaskName
    Write-Host "Task enabled and started: $TaskName" -ForegroundColor Green
    return
}

# ---------- default: register ----------
if (-not (Test-Path $Python)) { throw "Python not found: $Python" }
if (-not (Test-Path $Guard))  { throw "boot_guard.py not found: $Guard" }

$argLine   = '"{0}" --watch --interval 20' -f $Guard
$action    = New-ScheduledTaskAction -Execute $Python -Argument $argLine -WorkingDirectory $WorkDir
$trigger   = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings  = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([TimeSpan]::Zero)

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings -Description $Descr -Force | Out-Null

Write-Host "Registered: $TaskName" -ForegroundColor Green
Write-Host '  Trigger  : AtStartup (fires before any user logs on)'
Write-Host '  Run as   : SYSTEM / Highest'
Write-Host '  ExecLimit: none (the watchdog must stay alive indefinitely)'

Remove-Item -Path $StopMark -Force -ErrorAction SilentlyContinue

if (-not $NoStart) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host 'Started once now - all 4 services should be up within ~30 seconds.'
}

Write-Host ''
Write-Host 'Verify:' -ForegroundColor Cyan
Write-Host "  .\register_autostart.ps1 -Status"
Write-Host "  python `"$Guard`" --status"
Write-Host '  Get-Content D:\tmp\dragonserver_boot.log -Tail 20'
Write-Host ''
Write-Host 'To remove:' -ForegroundColor Cyan
Write-Host '  .\register_autostart.ps1 -Unregister'
