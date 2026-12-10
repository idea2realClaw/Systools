<#
.SYNOPSIS
  Deploy the legacy idea2real site (classic ASP + Access) under https://.../zju88/
.DESCRIPTION
  One-time elevated setup:
    1) install IIS + classic ASP + ISAPI + management tools
    2) create a 32-bit Classic application pool (Jet 4.0 / Access .mdb needs 32-bit)
    3) create site zju88 on 127.0.0.1:8085 rooted at D:\Github\old_idea2real\wwwroot
    4) enable parent paths, add index.asp as default document, grant write ACLs
    5) publish via Tailscale Funnel path /zju88/
  The task is idempotent: safe to run more than once.

  USAGE (elevated PowerShell):
    Set-ExecutionPolicy -Scope Process Bypass
    .\deploy_zju88_iis.ps1            # install + configure + funnel
    .\deploy_zju88_iis.ps1 -Status    # show current state
    .\deploy_zju88_iis.ps1 -Uninstall # remove site/pool and funnel path

  NOTE: keep this file ASCII-only so Windows PowerShell 5.1 parses it correctly.
  The IIS: drive only exists in Windows PowerShell 5.1. If launched from PowerShell
  7 (Core), the script automatically relaunches itself under 5.1, forwarding all
  arguments, so it works from either shell. Must still be run elevated.
#>
param(
  [switch]$Status,
  [switch]$Uninstall,
  [switch]$SkipFunnel,
  [string]$SiteName = 'zju88',
  [int]$Port = 8085,
  [string]$PhysicalPath = 'D:\Github\old_idea2real\wwwroot',
  [string]$FunnelPath = '/zju88/'
)

$ErrorActionPreference = 'Stop'
$PoolName = "$SiteName-pool"
$TsExe = 'C:\Program Files\Tailscale\tailscale.exe'
# Use the IPv4 literal, NOT "localhost": on this host localhost resolves to ::1
# first, and the site is bound to 127.0.0.1, which made Funnel/status probes 400.
$SiteUrl = "http://127.0.0.1:$Port"
$FunnelUrl = "https://weworkwos.tailf2b74d.ts.net$FunnelPath"

function Say($msg) { Write-Host "[zju88] $msg" }
function Warn($msg) { Write-Host "[zju88] WARN: $msg" -ForegroundColor Yellow }
function Fail($msg) { Write-Host "[zju88] ERROR: $msg" -ForegroundColor Red; exit 1 }

# The WebAdministration "IIS:" drive only exists in Windows PowerShell 5.1.
# In PowerShell 7 (Core) the module loads as a deserialized compatibility shim
# with no IIS: drive, which is why Set-ItemProperty "IIS:\..." fails.
# Re-launch under 5.1 automatically, forwarding every bound argument.
if ($PSEdition -eq 'Core') {
  $ps51 = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  if (-not (Test-Path $ps51)) { Fail 'Windows PowerShell 5.1 not found at System32; IIS: drive requires it.' }
  $forward = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath)
  foreach ($key in $PSBoundParameters.Keys) {
    $val = $PSBoundParameters[$key]
    if ($val -is [System.Management.Automation.SwitchParameter]) {
      if ($val.IsPresent) { $forward += "-$key" }
    } else {
      $forward += @("-$key", "$val")
    }
  }
  Say 'PowerShell Core detected; relaunching under Windows PowerShell 5.1 for the IIS: drive...'
  & $ps51 @forward
  exit $LASTEXITCODE
}

function Assert-Elevated {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $p = New-Object Security.Principal.WindowsPrincipal($id)
  if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Fail 'not elevated; open an elevated PowerShell and rerun.'
  }
}

function Get-IisFeatures {
  return @(
    'IIS-WebServerRole',
    'IIS-WebServer',
    'IIS-CommonHttpFeatures',
    'IIS-HttpErrors',
    'IIS-DefaultDocument',
    'IIS-DirectoryBrowsing',
    'IIS-StaticContent',
    'IIS-ApplicationDevelopment',
    'IIS-ASP',
    'IIS-ISAPIExtensions',
    'IIS-ISAPIFilter',
    'IIS-HealthAndDiagnostics',
    'IIS-HttpLogging',
    'IIS-Security',
    'IIS-RequestFiltering',
    'IIS-WebServerManagementTools',
    'IIS-ManagementConsole',
    'IIS-ManagementScriptingTools'
  )
}

function Ensure-Iis {
  $features = Get-IisFeatures
  $toEnable = @()
  foreach ($f in $features) {
    $s = Get-WindowsOptionalFeature -Online -FeatureName $f -ErrorAction SilentlyContinue
    if ($null -eq $s) { Warn "feature query unavailable for $f (assuming present)"; continue }
    if ($s.State -ne 'Enabled') { $toEnable += $f }
  }
  if ($toEnable.Count -eq 0) { Say 'IIS + classic ASP already enabled'; return }
  Say ("enabling IIS features: " + ($toEnable -join ', '))
  Enable-WindowsOptionalFeature -Online -FeatureName $toEnable -NoRestart -ErrorAction Stop | Out-Null
  Say 'IIS features enabled (no reboot requested)'
}

function Ensure-WebAdmin {
  if ($PSEdition -eq 'Core') {
    Fail 'IIS: drive is unavailable in PowerShell 7. This script must run under Windows PowerShell 5.1 (it should have relaunched automatically).'
  }
  Import-Module WebAdministration -ErrorAction SilentlyContinue
  if (-not (Get-Module -Name WebAdministration)) {
    Fail 'WebAdministration module missing; install IIS-ManagementScriptingTools (IIS Management Scripts and Tools).'
  }
  if (-not (Test-Path 'IIS:\')) {
    Fail 'IIS: drive not found after importing WebAdministration. Enable IIS-ManagementScriptingTools and rerun.'
  }
}

function Get-AspProviderState {
  # Classic ASP 2004-era sites almost always use Jet 4.0 (32-bit only).
  # Report what is registered so we can warn instead of guessing.
  $jet32 = Test-Path 'Registry::HKEY_CLASSES_ROOT\WOW6432Node\CLSID\{DEE35070-506B-11CF-B1AA-00AA00B5DE2B}'
  $jet64 = Test-Path 'Registry::HKEY_CLASSES_ROOT\CLSID\{DEE35070-506B-11CF-B1AA-00AA00B5DE2B}'
  $ace32 = Test-Path 'Registry::HKEY_CLASSES_ROOT\WOW6432Node\CLSID\{CDA05E34-1B82-4AD8-AF94-46B9D0D30BE8}'
  $ace64 = Test-Path 'Registry::HKEY_CLASSES_ROOT\CLSID\{CDA05E34-1B82-4AD8-AF94-46B9D0D30BE8}'
  [pscustomobject]@{ Jet32 = $jet32; Jet64 = $jet64; Ace32 = $ace32; Ace64 = $ace64 }
}

function Ensure-AppPool {
  Ensure-WebAdmin
  if (-not (Test-Path "IIS:\AppPools\$PoolName")) {
    Say "creating application pool $PoolName"
    New-WebAppPool -Name $PoolName -ErrorAction Stop | Out-Null
  } else { Say "application pool $PoolName exists" }
  # Jet OLEDB 4.0 is 32-bit only -> force 32-bit worker + Classic pipeline.
  Set-ItemProperty "IIS:\AppPools\$PoolName" -Name enable32BitAppOnWin64 -Value $true
  Set-ItemProperty "IIS:\AppPools\$PoolName" -Name managedPipelineMode -Value 'Classic'
  Set-ItemProperty "IIS:\AppPools\$PoolName" -Name managedRuntimeVersion -Value ''
  Set-ItemProperty "IIS:\AppPools\$PoolName" -Name autoStart -Value $true
  Say 'pool configured: 32-bit = true, pipeline = Classic, managed code = none'
}

function Unlock-IisSections {
  # Classic ASP config sections are locked by default (overrideModeDefault="Deny").
  # Site-level Set-WebConfigurationProperty throws FileLoadException unless the
  # sections are unlocked at server level first. appcmd unlock is idempotent.
  $appcmd = Join-Path $env:SystemRoot 'System32\inetsrv\appcmd.exe'
  if (-not (Test-Path $appcmd)) {
    Warn 'appcmd.exe not found; cannot unlock ASP config sections (site-level ASP settings may fail)'
    return
  }
  foreach ($sec in @('system.webServer/asp', 'system.webServer/defaultDocument')) {
    $out = & $appcmd unlock config "-section:$sec" 2>&1
    if ($LASTEXITCODE -ne 0) {
      Warn "unlock $sec failed (exit $LASTEXITCODE): $out"
    } else {
      Say "unlocked config section: $sec"
    }
  }
}

function Set-SiteConfig {
  param([string]$Filter, [string]$Name, $Value, [switch]$Add)
  try {
    $p = @{ pspath = "IIS:\Sites\$SiteName"; filter = $Filter; name = $Name; value = $Value; ErrorAction = 'Stop' }
    if ($Add) { Add-WebConfigurationProperty @p | Out-Null }
    else { Set-WebConfigurationProperty @p | Out-Null }
  } catch {
    Warn "could not configure [$Filter / $Name = $Value]: $($_.Exception.Message)"
  }
}

function Ensure-Site {
  Ensure-WebAdmin
  if (-not (Test-Path $PhysicalPath)) { Fail "site root missing: $PhysicalPath" }
  if (-not (Test-Path "IIS:\Sites\$SiteName")) {
    Say "creating site $SiteName on 127.0.0.1:$Port"
    New-Website -Name $SiteName -Port $Port -IPAddress '127.0.0.1' `
      -PhysicalPath $PhysicalPath -ApplicationPool $PoolName -Force | Out-Null
  } else {
    Say "site $SiteName exists; updating binding/root/pool"
    Set-ItemProperty "IIS:\Sites\$SiteName" -Name physicalPath -Value $PhysicalPath
    Set-ItemProperty "IIS:\Sites\$SiteName" -Name applicationPool -Value $PoolName
  }
  # unlock the ASP / defaultDocument sections so site-level overrides are allowed
  Unlock-IisSections
  # classic ASP: enable parent paths (many #include ../ and Server.MapPath(".."))
  Set-SiteConfig -Filter 'system.webServer/asp' -Name 'enableParentPaths' -Value $true
  # send detailed ASP errors to browser while validating the 20-year-old code
  Set-SiteConfig -Filter 'system.webServer/asp/errors' -Name 'errorMode' -Value 'Detailed'
  # legacy site declares charset=gb2312 (code page 936); tell classic ASP so
  # Response.Write of Chinese text is not mojibake under the default UTF-8.
  Set-SiteConfig -Filter 'system.webServer/asp' -Name 'codePage' -Value 936
  Set-SiteConfig -Filter 'system.webServer/asp' -Name 'charset' -Value 'gb2312'
  # default document index.asp first
  Set-SiteConfig -Filter 'system.webServer/defaultDocument/files' -Name '.' -Value @{ value = 'index.asp' } -Add
  Say 'site configured: parent paths on, index.asp default doc, detailed ASP errors'
}

function Ensure-BbsDatabasePath {
  # The 2009 forum hardcoded its old host path, e.g.
  #   StrDB = " E:\webhost\idea2real\wwwroot\bbs\access\idea2real_bbs_taiji.mdb"
  # which yields "not a valid path" after extraction to a new drive. Rewrite any
  # StrDB assignment ending in .mdb to a dynamic Server.MapPath. Idempotent.
  $dbInc = Join-Path $PhysicalPath 'bbs\inc\db_inc.asp'
  if (-not (Test-Path $dbInc)) { Say 'bbs db_inc.asp not found; skipping db path fix'; return }
  $bytes = [System.IO.File]::ReadAllBytes($dbInc)
  $enc = [System.Text.Encoding]::GetEncoding(936)  # GB2312 / GBK
  $text = $enc.GetString($bytes)
  $re = [regex]::new('(?im)^(\s*StrDB\s*=\s*)"[^"]*\.mdb"')
  $new = $re.Replace($text, '$1Server.MapPath("/bbs/access/idea2real_bbs_taiji.mdb")')
  if ($new -ne $text) {
    [System.IO.File]::WriteAllBytes($dbInc, $enc.GetBytes($new))
    Say 'bbs database path rewritten to dynamic Server.MapPath'
  } else {
    Say 'bbs database path already dynamic'
  }
}

function Ensure-Permissions {
  if (-not (Test-Path $PhysicalPath)) { Fail "site root missing: $PhysicalPath" }
  Say 'granting IIS identities Modify on site root (forum writes .mdb / upload dirs)'
  $targets = @('IIS_IUSRS', 'IUSR', "IIS AppPool\$PoolName")
  foreach ($t in $targets) {
    & icacls $PhysicalPath /grant "`"$t`":(OI)(CI)M" /T /Q 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { Warn "icacls grant failed for $t (exit $LASTEXITCODE)" }
  }
  Say 'ACLs applied recursively'
}

function Ensure-Funnel {
  if ($SkipFunnel) { Say 'Funnel step skipped (-SkipFunnel)'; return }
  if (-not (Test-Path $TsExe)) { Warn "tailscale.exe not found at $TsExe; mount manually"; return }
  Say "mounting $FunnelPath -> $SiteUrl"
  & $TsExe funnel --bg --set-path=$FunnelPath $SiteUrl 2>&1 | ForEach-Object { Say $_ }
  if ($LASTEXITCODE -ne 0) { Warn "Funnel command returned $LASTEXITCODE" }
  Say "expected public URL: $FunnelUrl"
}

function Show-Status {
  Ensure-WebAdmin
  Say '--- IIS features ---'
  foreach ($f in (Get-IisFeatures)) {
    $s = Get-WindowsOptionalFeature -Online -FeatureName $f -ErrorAction SilentlyContinue
    if ($null -ne $s) { Say ("  {0,-32} {1}" -f $f, $s.State) }
  }
  Say '--- provider registry ---'
  $p = Get-AspProviderState
  Say ("  Jet 4.0 32-bit = {0}; Jet 4.0 64-bit = {1}" -f $p.Jet32, $p.Jet64)
  Say ("  ACE 32-bit     = {0}; ACE 64-bit     = {1}" -f $p.Ace32, $p.Ace64)
  Say '--- app pool / site ---'
  if (Test-Path "IIS:\AppPools\$PoolName") {
    $ap = Get-Item "IIS:\AppPools\$PoolName"
    Say ("  pool {0}: state={1} x86={2} pipeline={3}" -f $PoolName, $ap.state, `
      $ap.enable32BitAppOnWin64, $ap.managedPipelineMode)
  } else { Say "  pool ${PoolName}: NOT FOUND" }
  if (Test-Path "IIS:\Sites\$SiteName") {
    $st = Get-Website -Name $SiteName
    Say ("  site {0}: state={1} port={2} root={3}" -f $SiteName, $st.state, `
      $st.bindings.Collection[0].bindingInformation, $st.physicalPath)
  } else { Say "  site ${SiteName}: NOT FOUND" }
  Say '--- local HTTP probe ---'
  try {
    $r = Invoke-WebRequest -Uri $SiteUrl -UseBasicParsing -TimeoutSec 10
    Say ("  {0} -> HTTP {1} ({2} bytes)" -f $SiteUrl, [int]$r.StatusCode, $r.RawContentLength)
  } catch {
    $code = if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 'n/a' }
    Say ("  {0} -> HTTP {1} ({2})" -f $SiteUrl, $code, $_.Exception.Message)
  }
  Say '--- Funnel rules ---'
  if (Test-Path $TsExe) { & $TsExe funnel status 2>&1 | ForEach-Object { Say $_ } }
}

function Remove-All {
  Ensure-WebAdmin
  if (Test-Path "IIS:\Sites\$SiteName") {
    Say "removing site $SiteName"; Remove-Website -Name $SiteName -ErrorAction Stop
  }
  if (Test-Path "IIS:\AppPools\$PoolName") {
    Say "removing pool $PoolName"; Remove-WebAppPool -Name $PoolName -ErrorAction Stop
  }
  Say 'site and pool removed (site files and Funnel rule left intact)'
  if (Test-Path $TsExe) { Say "to drop the public path manually: $TsExe funnel --bg --set-path=$FunnelPath off" }
}

Assert-Elevated
if ($Status) { Show-Status; exit 0 }
if ($Uninstall) { Remove-All; exit 0 }

Say "legacy site -> $PhysicalPath"
Say "IIS site $SiteName @ 127.0.0.1:$Port ; public $FunnelUrl"
Ensure-Iis
Ensure-AppPool
Ensure-Site
Ensure-BbsDatabasePath
Ensure-Permissions
$p = Get-AspProviderState
if (-not $p.Jet32 -and -not $p.Ace32) {
  Warn 'no 32-bit Jet/ACE provider found in registry; if ASP pages show "Provider not registered", install Access Database Engine 2016 (32-bit) Redistributable.'
}
Ensure-Funnel
Say 'DONE. Next: run with -Status, then open the public URL in a browser.'
