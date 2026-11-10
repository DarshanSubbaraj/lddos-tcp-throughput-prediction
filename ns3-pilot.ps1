[CmdletBinding()]
param(
    [string]$Ns3Root,
    [string]$WslPython = "python3",
    [string]$Config = "configs/ns3_pilot.toml",
    [switch]$Quick,
    [switch]$NewBatch,
    [switch]$Plan
)

$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$arguments = @("scripts/run_ns3_pilot.py")
$arguments += @("--config", $Config)
if ($Plan) {
    $arguments += "--plan"
} else {
    if ([string]::IsNullOrWhiteSpace($Ns3Root)) {
        throw "Provide -Ns3Root with the ns-3 source directory (for example /home/user/ns-3.46.1)."
    }
    $arguments += @("--ns3-root", $Ns3Root)
}
if ($Quick) { $arguments += "--quick" }
if ($NewBatch) { $arguments += "--new-batch" }

if ($IsLinux -or $IsMacOS) {
    & python3 @arguments
    exit $LASTEXITCODE
}

$driveLetter = [System.IO.Path]::GetPathRoot($projectRoot).Substring(0, 1).ToLowerInvariant()
$relativeWindowsPath = $projectRoot.Substring(3).Replace('\', '/')
$wslProjectRoot = "/mnt/$driveLetter/$relativeWindowsPath"
$wslScript = "$wslProjectRoot/scripts/run_ns3_pilot.py"
$wslArguments = @($wslScript)
if ($arguments.Count -gt 1) {
    $wslArguments += $arguments[1..($arguments.Count - 1)]
}
# wsl.exe treats backslashes in argument values as escape characters. Convert
# the config to an absolute WSL path so both `configs/foo.toml` and
# `configs\foo.toml` work identically from PowerShell.
$configWindowsPath = if ([System.IO.Path]::IsPathRooted($Config)) {
    [System.IO.Path]::GetFullPath($Config)
} else {
    [System.IO.Path]::GetFullPath((Join-Path $projectRoot $Config))
}
$configDrive = [System.IO.Path]::GetPathRoot($configWindowsPath).Substring(0, 1).ToLowerInvariant()
$configRelative = $configWindowsPath.Substring(3).Replace('\', '/')
$wslConfigPath = "/mnt/$configDrive/$configRelative"
$configIndex = [Array]::IndexOf($wslArguments, "--config")
if ($configIndex -ge 0 -and $configIndex + 1 -lt $wslArguments.Count) {
    $wslArguments[$configIndex + 1] = $wslConfigPath
}
& wsl.exe $WslPython @wslArguments
exit $LASTEXITCODE
