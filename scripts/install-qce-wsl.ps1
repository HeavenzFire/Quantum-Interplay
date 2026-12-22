[CmdletBinding()]
param(
    [string]$Distro = "Ubuntu",
    [string]$RepoPath = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [int]$MinimumFreeMemoryMB = 1536,
    [int]$MinimumFreeDiskGB = 8
)

$ErrorActionPreference = "Stop"

function Invoke-Wsl([string[]]$Arguments) {
    & wsl.exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "WSL command failed (exit $LASTEXITCODE): wsl $($Arguments -join ' ')"
    }
}

Write-Host "QCE WSL2 bootstrap"
Write-Host "Repository: $RepoPath"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from an elevated PowerShell window."
}

$os = Get-CimInstance Win32_OperatingSystem
$freeMemoryMB = [math]::Floor($os.FreePhysicalMemory / 1024)
$systemDrive = Get-PSDrive -Name $env:SystemDrive.TrimEnd(":")
$freeDiskGB = [math]::Round($systemDrive.Free / 1GB, 2)

Write-Host "Free RAM: $freeMemoryMB MB (minimum $MinimumFreeMemoryMB MB)"
Write-Host "Free disk: $freeDiskGB GB (minimum $MinimumFreeDiskGB GB)"
if ($freeMemoryMB -lt $MinimumFreeMemoryMB -or $systemDrive.Free -lt ($MinimumFreeDiskGB * 1GB)) {
    throw "Insufficient headroom. Close or finish existing workloads, then rerun. No installation was attempted."
}

foreach ($feature in @("Microsoft-Windows-Subsystem-Linux", "VirtualMachinePlatform")) {
    $state = (Get-WindowsOptionalFeature -Online -FeatureName $feature).State
    if ($state -ne "Enabled") {
        throw "Windows feature $feature is $state. Enable it and reboot before continuing."
    }
}

$distros = @(& wsl.exe --list --quiet 2>$null | ForEach-Object { ($_ -replace [string][char]0, "").Trim() } | Where-Object { $_ })
if ($LASTEXITCODE -ne 0) { throw "Unable to query WSL distributions." }

if ($distros -notcontains $Distro) {
    Write-Host "Installing $Distro through WSL web download..."
    Invoke-Wsl @("--install", "--web-download", "-d", $Distro, "--no-launch")
    $deadline = (Get-Date).AddMinutes(8)
    do {
        Start-Sleep -Seconds 5
        $distros = @(& wsl.exe --list --quiet 2>$null | ForEach-Object { ($_ -replace [string][char]0, "").Trim() } | Where-Object { $_ })
        if ($distros -contains $Distro) { break }
    } while ((Get-Date) -lt $deadline)
    if ($distros -notcontains $Distro) {
        throw "$Distro did not register before timeout. Check WSL/App Installer logs and rerun."
    }
}

$repoFull = (Resolve-Path $RepoPath).Path
$repoWsl = (& wsl.exe -- wslpath -a $repoFull).Trim()
if ($LASTEXITCODE -ne 0 -or -not $repoWsl) { throw "Could not translate repository path into WSL." }
$repoQuoted = "'" + $repoWsl.Replace("'", "'\''") + "'"

$bootstrap = @'
set -euo pipefail
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y bubblewrap util-linux python3 python3-venv python3-pip git
python3 -m venv "$HOME/.venvs/qce"
"$HOME/.venvs/qce/bin/python" -m pip install --upgrade pip
"$HOME/.venvs/qce/bin/python" -m pip install -e __REPO__ pytest
"$HOME/.venvs/qce/bin/python" -m pytest __REPO__/tests/test_qce.py -q
"$HOME/.venvs/qce/bin/python" -m qce doctor
"$HOME/.venvs/qce/bin/python" -m qce run --workspace __REPO__ --timeout 10 --memory-mb 256 -- python3 -I -c "print('QCE_SANDBOX_OK')"
'@
$bootstrap = $bootstrap.Replace("__REPO__", $repoQuoted)

Write-Host "Installing Linux dependencies, Python package, tests and smoke test..."
Invoke-Wsl @("-d", $Distro, "--exec", "bash", "-lc", $bootstrap)
Write-Host "QCE bootstrap and smoke test completed successfully."
