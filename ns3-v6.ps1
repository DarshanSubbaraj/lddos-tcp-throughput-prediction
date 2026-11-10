[CmdletBinding()]
param(
    [string]$Ns3Root,
    [string]$WslPython = "python3",
    [ValidateSet("0", "1", "2", "3", "all")]
    [string]$Stage = "0",
    [switch]$G6,
    [switch]$Plan,
    [switch]$NewBatch,
    [string]$Batch
)

$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$driveLetter = [System.IO.Path]::GetPathRoot($projectRoot).Substring(0, 1).ToLowerInvariant()
$relativeWindowsPath = $projectRoot.Substring(3).Replace('\', '/')
$wslProjectRoot = "/mnt/$driveLetter/$relativeWindowsPath"
$wslScript = "$wslProjectRoot/scripts/run_ns3_v6.py"

$arguments = @($wslScript)
if ($Plan) { $arguments += "--plan" }
if ($G6) { $arguments += "--g6" }
if (-not $G6) { $arguments += @("--stage", $Stage) }
if ($NewBatch) { $arguments += "--new-batch" }
if ($Batch) { $arguments += @("--batch", $Batch) }
if (-not $Plan) {
    if ([string]::IsNullOrWhiteSpace($Ns3Root)) {
        throw "Provide -Ns3Root, for example /home/<user>/ns-3.46.1."
    }
    $arguments += @("--ns3-root", $Ns3Root)
}

& wsl.exe $WslPython @arguments
exit $LASTEXITCODE
