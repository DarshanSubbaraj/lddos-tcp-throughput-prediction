[CmdletBinding()]
param(
    [ValidateSet('Full', 'Pilot', 'Smoke', 'Calibration', 'CalibrationP500')]
    [string]$Mode = 'Pilot',
    [switch]$NewBatch
)

$ErrorActionPreference = 'Stop'
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
$Invariant = [System.Globalization.CultureInfo]::InvariantCulture
$ProjectRoot = $PSScriptRoot
$ComposeFile = Join-Path $ProjectRoot 'docker\docker-compose.yml'
$DockerBuildContext = Join-Path $ProjectRoot 'docker'
$PythonSource = Join-Path $ProjectRoot 'src'
$RunRoot = Join-Path $ProjectRoot 'runs'
$StatePath = Join-Path $RunRoot ('.{0}-state.json' -f $Mode.ToLowerInvariant())
$RunnerSchemaVersion = if ($Mode -eq 'CalibrationP500') { 10 } else { 9 }
New-Item -ItemType Directory -Force -Path $RunRoot | Out-Null

function Write-Utf8NoBom([string]$Path, [string]$Content) {
    $Encoding = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllText($Path, $Content, $Encoding)
}

function Save-State([System.Collections.IDictionary]$State) {
    $Temporary = $StatePath + '.tmp'
    Write-Utf8NoBom $Temporary ($State | ConvertTo-Json -Depth 6)
    Move-Item -Force -LiteralPath $Temporary -Destination $StatePath
}

function Get-FileSha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

function Get-RelativePathCompat([string]$BasePath, [string]$Path) {
    # System.IO.Path.GetRelativePath is unavailable in Windows PowerShell 5.1's
    # .NET Framework. Every provenance input is required to live below ProjectRoot,
    # so a validated prefix removal is both portable and deterministic.
    $BaseFull = [System.IO.Path]::GetFullPath($BasePath).TrimEnd([char[]]@('\', '/'))
    $PathFull = [System.IO.Path]::GetFullPath($Path)
    $Prefix = $BaseFull + [System.IO.Path]::DirectorySeparatorChar
    if (-not $PathFull.StartsWith($Prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Provenance path is outside the project root: $PathFull"
    }
    return $PathFull.Substring($Prefix.Length)
}

function Get-SourceTreeSha256([string[]]$Paths) {
    $Lines = foreach ($Path in ($Paths | Sort-Object)) {
        $Relative = (Get-RelativePathCompat $ProjectRoot $Path).Replace('\', '/')
        '{0}  {1}' -f (Get-FileSha256 $Path), $Relative
    }
    $Hasher = [System.Security.Cryptography.SHA256]::Create()
    try {
        $Bytes = [System.Text.Encoding]::UTF8.GetBytes(($Lines -join "`n") + "`n")
        return ([System.BitConverter]::ToString($Hasher.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant()
    }
    finally {
        $Hasher.Dispose()
    }
}

if ((-not $NewBatch) -and (Test-Path -LiteralPath $StatePath)) {
    $ExistingState = Get-Content -Raw -LiteralPath $StatePath | ConvertFrom-Json
    if ([int]$ExistingState.schema_version -lt $RunnerSchemaVersion) {
        throw "The existing $Mode batch used the obsolete catch-up sampler. Preserve it as diagnostic evidence and run: .\pilot.ps1 -Mode $Mode -NewBatch"
    }
    $BatchId = [string]$ExistingState.batch_id
    if ($ExistingState.completed) {
        Write-Host "The $Mode batch $BatchId is already complete."
        Write-Host "Use -NewBatch only when you intentionally want a fresh independent batch."
        Write-Host "Canonical data: $(Join-Path (Join-Path $ProjectRoot 'data\canonical') $BatchId)"
        exit 0
    }
    Write-Host "Resuming incomplete $Mode batch: $BatchId"
}
else {
    $BatchId = ('{0}-' -f $Mode.ToLowerInvariant()) + [DateTimeOffset]::UtcNow.ToString('yyyyMMddTHHmmssZ')
    Save-State ([ordered]@{
        schema_version = $RunnerSchemaVersion
        mode = $Mode
        batch_id = $BatchId
        completed = $false
        created_utc = [DateTimeOffset]::UtcNow.ToString('o')
        accepted_run_ids = @()
    })
    Write-Host "Created new $Mode batch: $BatchId"
}

$BatchRoot = Join-Path $RunRoot $BatchId
$StagingRoot = Join-Path $BatchRoot 'staging'
$AcceptedRoot = Join-Path (Join-Path $ProjectRoot 'data\canonical') $BatchId
$QuarantineRoot = Join-Path $BatchRoot 'quarantine'
New-Item -ItemType Directory -Force -Path $StagingRoot, $AcceptedRoot, $QuarantineRoot | Out-Null
$DiagnosticOnlyMarker = Join-Path $BatchRoot 'DIAGNOSTIC_ONLY.json'
if ((-not $NewBatch) -and (Test-Path -LiteralPath $DiagnosticOnlyMarker)) {
    throw "Batch $BatchId is marked diagnostic-only and must not be resumed. Use -NewBatch only after intentionally revising the p500 pacing design."
}

$SavedErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
docker info *> $null
$DockerInfoExit = $LASTEXITCODE
$ErrorActionPreference = $SavedErrorActionPreference
if ($DockerInfoExit -ne 0) {
    throw 'Docker Desktop Linux engine is not running. Start Docker Desktop and rerun this same command; the batch will resume.'
}

$env:PYTHONPATH = $PythonSource
python -c "import numpy,pandas; print('Python dataset dependencies ready')"
if ($LASTEXITCODE -ne 0) { throw 'Python dependencies are missing. Run: python -m pip install -e .' }

$WarmupSeconds = if ($Mode -eq 'Smoke') { 2.0 } else { 30.0 }
$MeasurementSeconds = if ($Mode -eq 'Smoke') { 5.0 } else { 120.0 }
$PreAttackBaselineSeconds = if ($Mode -eq 'Smoke') { 1.0 } else { 20.0 }
$SampleIntervalSeconds = 0.05
$IsControlledCalibration = $Mode -in @('Calibration', 'CalibrationP500')
$Repetitions = if ($Mode -eq 'Smoke') { 1 } elseif ($Mode -eq 'Pilot' -or $IsControlledCalibration) { 3 } else { 10 }
$QueueLimitPackets = if ($IsControlledCalibration) { 300 } else { 1000 }
$TbfBurst = '64kb'
$DisableOffload = if ($IsControlledCalibration) { 1 } else { 0 }
if ($Mode -eq 'Calibration') {
    # Mechanism-identification batch: no injected random loss, and the constant
    # control exactly matches the periodic attack's average 1,000 pps/attacker.
    $Scenarios = @(
        [pscustomobject]@{ Name = 'cal-benign'; Class = 'benign'; Pattern = 'none'; Attackers = 0; Rate = 0; Period = 0; Duty = 0; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0%' },
        [pscustomobject]@{ Name = 'cal-constant-udp'; Class = 'constant_udp'; Pattern = 'constant'; Attackers = 2; Rate = 1000; Period = 0; Duty = 1; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0%' },
        [pscustomobject]@{ Name = 'cal-lddos-p250ms'; Class = 'lddos'; Pattern = 'periodic'; Attackers = 2; Rate = 10000; Period = 0.25; Duty = 0.10; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0%' }
    )
}
elseif ($Mode -eq 'CalibrationP500') {
    # RTO-mechanism extension. The 500 ms period is close to the 476 ms benign
    # median RTO observed in the completed p250 calibration. Offered load and
    # every network setting remain matched to the p250 calibration.
    $Scenarios = @(
        [pscustomobject]@{ Name = 'cal-p500-benign'; Class = 'benign'; Pattern = 'none'; Attackers = 0; Rate = 0; Period = 0; Duty = 0; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0%' },
        [pscustomobject]@{ Name = 'cal-p500-constant-udp'; Class = 'constant_udp'; Pattern = 'constant'; Attackers = 4; Rate = 500; Period = 0; Duty = 1; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0%' },
        [pscustomobject]@{ Name = 'cal-p500-lddos'; Class = 'lddos'; Pattern = 'periodic'; Attackers = 4; Rate = 5000; Period = 0.50; Duty = 0.10; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0%' }
    )
}
else {
    $Scenarios = @(
        [pscustomobject]@{ Name = 'benign'; Class = 'benign'; Pattern = 'none'; Attackers = 0; Rate = 0; Period = 0; Duty = 0; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0.1%' },
        [pscustomobject]@{ Name = 'constant-udp'; Class = 'constant_udp'; Pattern = 'constant'; Attackers = 2; Rate = 500; Period = 0; Duty = 1; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0.1%' },
        [pscustomobject]@{ Name = 'lddos-p200ms'; Class = 'lddos'; Pattern = 'periodic'; Attackers = 2; Rate = 5000; Period = 0.2; Duty = 0.10; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0.1%' }
    )
}
if ($Mode -notin @('Smoke', 'Calibration', 'CalibrationP500')) {
    $Scenarios += @(
        [pscustomobject]@{ Name = 'lddos-p500ms'; Class = 'lddos'; Pattern = 'periodic'; Attackers = 2; Rate = 5000; Period = 0.5; Duty = 0.10; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0.1%' },
        [pscustomobject]@{ Name = 'lddos-p1000ms'; Class = 'lddos'; Pattern = 'periodic'; Attackers = 2; Rate = 5000; Period = 1.0; Duty = 0.10; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '0.1%' }
    )
}
if ($Mode -eq 'Full') {
    $Scenarios += @(
        [pscustomobject]@{ Name = 'capacity-50mbit'; Class = 'capacity_drop'; Pattern = 'none'; Attackers = 0; Rate = 0; Period = 0; Duty = 0; BottleneckRate = '50mbit'; Delay = '20ms'; Loss = '0.1%' },
        [pscustomobject]@{ Name = 'delay-50ms'; Class = 'delay_increase'; Pattern = 'none'; Attackers = 0; Rate = 0; Period = 0; Duty = 0; BottleneckRate = '100mbit'; Delay = '50ms'; Loss = '0.1%' },
        [pscustomobject]@{ Name = 'loss-1pct'; Class = 'random_loss'; Pattern = 'none'; Attackers = 0; Rate = 0; Period = 0; Duty = 0; BottleneckRate = '100mbit'; Delay = '20ms'; Loss = '1.0%' }
    )
}

# Build every scenario/repetition first, then deterministically shuffle it from the batch ID.
# Resuming the same batch recreates the same order without storing mutable scheduler state.
$RunPlan = @()
foreach ($Scenario in $Scenarios) {
    for ($Repetition = 1; $Repetition -le $Repetitions; $Repetition++) {
        $RunPlan += [pscustomobject]@{ Scenario = $Scenario; Repetition = $Repetition }
    }
}
$Hasher = [System.Security.Cryptography.SHA256]::Create()
try {
    $SeedBytes = $Hasher.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($BatchId))
}
finally {
    $Hasher.Dispose()
}
$Seed = [System.BitConverter]::ToInt32($SeedBytes, 0) -band 0x7fffffff
$Random = [System.Random]::new($Seed)
if ($IsControlledCalibration) {
    $BlockedPlan = @()
    for ($Repetition = 1; $Repetition -le $Repetitions; $Repetition++) {
        $Block = @($RunPlan | Where-Object Repetition -eq $Repetition)
        for ($Index = $Block.Count - 1; $Index -gt 0; $Index--) {
            $SwapIndex = $Random.Next($Index + 1)
            $TemporaryRun = $Block[$Index]
            $Block[$Index] = $Block[$SwapIndex]
            $Block[$SwapIndex] = $TemporaryRun
        }
        $BlockedPlan += $Block
    }
    $RunPlan = $BlockedPlan
}
else {
    for ($Index = $RunPlan.Count - 1; $Index -gt 0; $Index--) {
        $SwapIndex = $Random.Next($Index + 1)
        $TemporaryRun = $RunPlan[$Index]
        $RunPlan[$Index] = $RunPlan[$SwapIndex]
        $RunPlan[$SwapIndex] = $TemporaryRun
    }
}

Write-Host 'Building local experiment image...'
$SavedErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
docker build --tag lddos-rebuild-runner:local $DockerBuildContext
$BuildExit = $LASTEXITCODE
$ErrorActionPreference = $SavedErrorActionPreference
if ($BuildExit -ne 0) { throw 'Docker image build failed. Rerun the same command after correcting the error.' }
$DockerImageId = (docker image inspect lddos-rebuild-runner:local --format '{{.Id}}' | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or -not $DockerImageId) { throw 'Could not record the built Docker image ID.' }
$DockerRootFsLayers = @((docker image inspect lddos-rebuild-runner:local --format '{{json .RootFS.Layers}}' | ConvertFrom-Json))
$ProvenanceFiles = @(
    (Join-Path $DockerBuildContext 'Dockerfile'),
    (Join-Path $DockerBuildContext 'docker-compose.yml'),
    (Join-Path $DockerBuildContext 'bottleneck.sh')
) + @(
    Get-ChildItem -LiteralPath (Join-Path $DockerBuildContext 'src') -File -Recurse | ForEach-Object FullName
) + @(
    (Join-Path $ProjectRoot 'pilot.ps1'),
    (Join-Path $ProjectRoot 'configs\experiment.toml')
)
$SourceTreeSha256 = Get-SourceTreeSha256 $ProvenanceFiles
$ExecutableHashLines = @(docker run --rm --entrypoint sha256sum lddos-rebuild-runner:local `
    /usr/local/bin/tcp_probe /usr/local/bin/tcp_server /usr/local/bin/burst_sender /usr/local/bin/bottleneck.sh)
if ($LASTEXITCODE -ne 0 -or $ExecutableHashLines.Count -ne 4) {
    throw 'Could not record stable hashes for the experiment executables.'
}
$ExecutableSha256 = [ordered]@{}
foreach ($Line in $ExecutableHashLines) {
    if ($Line -notmatch '^([0-9a-f]{64})\s+(.+)$') { throw "Unexpected sha256sum output: $Line" }
    $ExecutableSha256[[System.IO.Path]::GetFileName($Matches[2])] = $Matches[1]
}

$Reports = @()
$RunNumber = 0
foreach ($PlannedRun in $RunPlan) {
        $Scenario = $PlannedRun.Scenario
        $Repetition = [int]$PlannedRun.Repetition
        $RunNumber++
        $RunId = '{0}-r{1:d2}' -f $Scenario.Name, $Repetition
        $AcceptedCsv = Join-Path $AcceptedRoot ($RunId + '.csv')
        if (Test-Path -LiteralPath $AcceptedCsv) {
            $SavedValidation = Join-Path (Join-Path (Join-Path $AcceptedRoot 'evidence') $RunId) 'validation.json'
            if (Test-Path -LiteralPath $SavedValidation) {
                $Reports += (Get-Content -Raw -LiteralPath $SavedValidation | ConvertFrom-Json)
            }
            else {
                $RowCount = [Math]::Max(0, (Get-Content -LiteralPath $AcceptedCsv).Count - 1)
                $Reports += [pscustomobject]@{
                    run_id = $RunId; status = 'accepted'; rows = $RowCount
                    expected_rows = [int]($MeasurementSeconds / $SampleIntervalSeconds)
                    reasons = @('Skipped because this run was already accepted')
                }
            }
            Write-Host "[$RunNumber] Skipping already accepted run $RunId"
            continue
        }

        $RunBase = Join-Path $StagingRoot $RunId
        New-Item -ItemType Directory -Force -Path $RunBase | Out-Null
        $PriorAttempts = @(Get-ChildItem -LiteralPath $RunBase -Directory -Filter 'attempt-*' -ErrorAction SilentlyContinue)
        $AttemptNumber = $PriorAttempts.Count + 1
        $AttemptId = 'attempt-{0:d3}' -f $AttemptNumber
        $RunDirectory = Join-Path $RunBase $AttemptId
        New-Item -ItemType Directory -Force -Path $RunDirectory | Out-Null

        $ExperimentStartNs = ([int64][DateTimeOffset]::UtcNow.AddSeconds(20).ToUnixTimeMilliseconds()) * 1000000
        $MeasurementStartNs = $ExperimentStartNs + [int64]($WarmupSeconds * 1000000000)
        $AttackPhaseSeconds = 0.0
        if ($Scenario.Pattern -eq 'periodic' -and -not $IsControlledCalibration) {
            $PhaseRangeSeconds = [double]$Scenario.Period
            $PhaseHasher = [System.Security.Cryptography.SHA256]::Create()
            try {
                $PhaseBytes = $PhaseHasher.ComputeHash(
                    [System.Text.Encoding]::UTF8.GetBytes("$BatchId|$RunId|phase")
                )
            }
            finally {
                $PhaseHasher.Dispose()
            }
            $PhaseUnit = [System.BitConverter]::ToUInt32($PhaseBytes, 0) / [double][uint32]::MaxValue
            $AttackPhaseSeconds = $PhaseUnit * $PhaseRangeSeconds
        }
        $EffectiveBaselineSeconds = if ($Scenario.Pattern -eq 'none') { 0.0 } else { $PreAttackBaselineSeconds }
        $TreatmentStartNs = $MeasurementStartNs + [int64]($EffectiveBaselineSeconds * 1000000000)
        $AttackStartNs = $TreatmentStartNs + [int64]($AttackPhaseSeconds * 1000000000)
        $AttackEndNs = $MeasurementStartNs + [int64]($MeasurementSeconds * 1000000000)
        $AttackDurationSeconds = $MeasurementSeconds - $EffectiveBaselineSeconds
        if ($AttackDurationSeconds -le 0) { throw "Attack duration is not positive for $RunId" }
        $Manifest = [ordered]@{
            schema_version = $RunnerSchemaVersion; batch_id = $BatchId; run_id = $RunId; attempt_id = $AttemptId
            mode = $Mode; scenario_class = $Scenario.Class; condition_id = $Scenario.Name; repetition = $Repetition
            collection_order = $RunNumber
            experiment_start_epoch_ns = $ExperimentStartNs
            measurement_start_epoch_ns = $MeasurementStartNs
            attack_start_epoch_ns = $AttackStartNs
            attack_end_epoch_ns = $AttackEndNs
            treatment_start_epoch_ns = $TreatmentStartNs
            warmup_s = $WarmupSeconds; measurement_s = $MeasurementSeconds
            pre_attack_baseline_s = $EffectiveBaselineSeconds
            attack_phase_s = $AttackPhaseSeconds
            attack_duration_s = $AttackDurationSeconds
            sample_interval_s = $SampleIntervalSeconds; active_attackers = $Scenario.Attackers
            traffic_pattern = $Scenario.Pattern
            burst_rate_pps = $Scenario.Rate; attack_period_s = $Scenario.Period
            attack_duty_cycle = $Scenario.Duty; attack_payload_bytes = 1400
            bottleneck_rate = $Scenario.BottleneckRate
            bottleneck_delay = $Scenario.Delay
            bottleneck_loss = $Scenario.Loss
            queue_limit_packets = $QueueLimitPackets
            tbf_burst = $TbfBurst
            disable_offload = [bool]$DisableOffload
            docker_image_id = $DockerImageId
            docker_rootfs_layers = $DockerRootFsLayers
            source_tree_sha256 = $SourceTreeSha256
            dockerfile_sha256 = (Get-FileSha256 (Join-Path $DockerBuildContext 'Dockerfile'))
            experiment_config_sha256 = (Get-FileSha256 (Join-Path $ProjectRoot 'configs\experiment.toml'))
            runtime_executable_sha256 = $ExecutableSha256
        }
        Write-Utf8NoBom (Join-Path $RunDirectory 'manifest.json') ($Manifest | ConvertTo-Json -Depth 8)

        $env:BATCH_ID = $BatchId
        $env:RUN_ID = $RunId
        $env:ATTEMPT_ID = $AttemptId
        $env:COMPOSE_PROJECT_NAME = ((('lddos' + $BatchId + $RunNumber) -replace '[^a-zA-Z0-9_-]', '')).ToLowerInvariant()
        $env:EXPERIMENT_START_EPOCH_NS = $ExperimentStartNs.ToString($Invariant)
        $env:ATTACK_START_EPOCH_NS = $AttackStartNs.ToString($Invariant)
        $env:ATTACK_END_EPOCH_NS = $AttackEndNs.ToString($Invariant)
        $env:TREATMENT_START_EPOCH_NS = $TreatmentStartNs.ToString($Invariant)
        $env:ATTACK_DURATION_S = $AttackDurationSeconds.ToString($Invariant)
        $env:ATTACK_PHASE_S = $AttackPhaseSeconds.ToString($Invariant)
        $env:PRE_ATTACK_BASELINE_S = $EffectiveBaselineSeconds.ToString($Invariant)
        $env:WARMUP_S = $WarmupSeconds.ToString($Invariant)
        $env:MEASUREMENT_S = $MeasurementSeconds.ToString($Invariant)
        $env:SAMPLE_INTERVAL_S = $SampleIntervalSeconds.ToString($Invariant)
        $env:SCENARIO_CLASS = [string]$Scenario.Class
        $env:CONDITION_ID = [string]$Scenario.Name
        $env:TRAFFIC_PATTERN = [string]$Scenario.Pattern
        $env:ACTIVE_ATTACKERS = ([int]$Scenario.Attackers).ToString($Invariant)
        $env:BURST_RATE_PPS = ([double]$Scenario.Rate).ToString($Invariant)
        $env:ATTACK_PERIOD_S = ([double]$Scenario.Period).ToString($Invariant)
        $env:ATTACK_DUTY_CYCLE = ([double]$Scenario.Duty).ToString($Invariant)
        $env:ATTACK_PAYLOAD_BYTES = '1400'
        $env:BOTTLENECK_RATE = [string]$Scenario.BottleneckRate
        $env:BOTTLENECK_DELAY = [string]$Scenario.Delay
        $env:BOTTLENECK_LOSS = [string]$Scenario.Loss
        $env:QUEUE_LIMIT_PACKETS = $QueueLimitPackets.ToString($Invariant)
        $env:TBF_BURST = $TbfBurst
        $env:DISABLE_OFFLOAD = $DisableOffload.ToString($Invariant)

        Write-Host "[$RunNumber] Running $RunId ($AttemptId)..."
        $SavedErrorActionPreference = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        docker compose --ansi never -f $ComposeFile down --volumes --remove-orphans *> $null
        $ComposeExit = -1
        try {
            docker compose --ansi never -f $ComposeFile up --abort-on-container-exit --exit-code-from client --force-recreate 2>&1 |
                Tee-Object -FilePath (Join-Path $RunDirectory 'compose.log')
            $ComposeExit = $LASTEXITCODE
        }
        finally {
            docker compose --ansi never -f $ComposeFile down --volumes --remove-orphans | Out-Null
            $ErrorActionPreference = $SavedErrorActionPreference
        }
        if ($ComposeExit -ne 0) {
            Write-Warning "$RunId returned Docker exit code $ComposeExit; validation will quarantine this attempt."
        }

        $ResultText = (python -m lddos_research.cli finalize-run `
            --run-dir $RunDirectory --accepted-dir $AcceptedRoot --quarantine-dir $QuarantineRoot | Out-String)
        if ($LASTEXITCODE -ne 0) { throw "Finalization failed for $RunId. Rerun to retry this run." }
        $Result = $ResultText | ConvertFrom-Json
        $Reports += $Result
        Write-Host ("{0}: {1} ({2}/{3} rows)" -f $RunId, $Result.status, $Result.rows, $Result.expected_rows)

        $AcceptedIds = @(Get-ChildItem -LiteralPath $AcceptedRoot -File -Filter '*.csv' | ForEach-Object BaseName)
        Save-State ([ordered]@{
            schema_version = $RunnerSchemaVersion; mode = $Mode; batch_id = $BatchId; completed = $false
            updated_utc = [DateTimeOffset]::UtcNow.ToString('o'); accepted_run_ids = $AcceptedIds
        })
}

$AcceptedCount = @($Reports | Where-Object status -eq 'accepted').Count
$QuarantinedCount = @($Reports | Where-Object status -eq 'quarantined').Count
$ExpectedRunCount = $Scenarios.Count * $Repetitions
$Complete = $AcceptedCount -eq $ExpectedRunCount
$Summary = [ordered]@{
    batch_id = $BatchId; mode = $Mode; completed = $Complete
    completed_utc = [DateTimeOffset]::UtcNow.ToString('o')
    expected_runs = $ExpectedRunCount; accepted = $AcceptedCount; quarantined_this_pass = $QuarantinedCount
    run_order = @($RunPlan | ForEach-Object { '{0}-r{1:d2}' -f $_.Scenario.Name, $_.Repetition })
    reports = $Reports
}
$ReportPath = Join-Path $BatchRoot 'pilot_report.json'
Write-Utf8NoBom $ReportPath ($Summary | ConvertTo-Json -Depth 8)
$AcceptedIds = @(Get-ChildItem -LiteralPath $AcceptedRoot -File -Filter '*.csv' | ForEach-Object BaseName)
Save-State ([ordered]@{
    schema_version = $RunnerSchemaVersion; mode = $Mode; batch_id = $BatchId; completed = $Complete
    updated_utc = [DateTimeOffset]::UtcNow.ToString('o'); accepted_run_ids = $AcceptedIds
})

Write-Host ''
Write-Host "Batch status: $AcceptedCount/$ExpectedRunCount accepted"
Write-Host "Report: $ReportPath"
Write-Host "Accepted canonical data: $AcceptedRoot"
if (-not $Complete) {
    Write-Host 'Rerun the same command to continue with the first unfinished run.'
    exit 2
}

