# LOCAL-004-A: focused native Windows acceptance, synthetic only.
# Run from a dedicated PowerShell, with operator-verified absolute executables.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$GitExecutable,
    [Parameter(Mandatory=$true)][string]$PythonExecutable,
    [string]$RepoRoot = (Get-Location).Path
)
$ErrorActionPreference = 'Stop'
$Target = 'fc2c6f7676f5e5e821ed538a531fb4152a4df99f'
$Done = @()
$Stage = 'A01'
$Result = 'INCOMPLETE'
$SavedEnv = @{}
$EnvIsolated = $false
$OldLocation = Get-Location
$Evidence = $null
$Work = $null
$Py = $null

function Check-Native([string]$Label) {
    if ($LASTEXITCODE -ne 0) { throw "$Label failed (exit $LASTEXITCODE)" }
}

# Python wrapper saves raw logs create-only; no shell or arbitrary commands.
$Runner = @'
import subprocess, sys
with open(sys.argv[1], 'xb') as out, open(sys.argv[2], 'xb') as err:
    try:
        result = subprocess.run(sys.argv[4:], stdout=out, stderr=err, timeout=int(sys.argv[3]), check=False)
    except subprocess.TimeoutExpired:
        err.write(b'LOCAL004_STEP_TIMEOUT\n')
        sys.exit(124)
sys.exit(result.returncode)
'@

function Run-Step {
    param([string]$Name, [string[]]$Arguments, [int]$Timeout=120)
    $Out = Join-Path $Evidence ($Name + '.stdout')
    $Err = Join-Path $Evidence ($Name + '.stderr')
    & $Py -c $Runner $Out $Err "$Timeout" $Py @Arguments
    Check-Native $Name
    Write-Host "$Name PASS"
}

try {
    if ($env:OS -ne 'Windows_NT') { throw 'Windows required' }
    foreach ($Executable in @($GitExecutable,$PythonExecutable)) {
        if ($Executable -notmatch '^[A-Za-z]:[\\/]' -or
            -not (Test-Path -LiteralPath $Executable -PathType Leaf) -or
            [IO.Path]::GetExtension($Executable) -ne '.exe') {
            throw 'Use verified absolute native executable paths'
        }
    }
    $Git = (Resolve-Path -LiteralPath $GitExecutable).Path
    $Python = (Resolve-Path -LiteralPath $PythonExecutable).Path
    $Repo = (Resolve-Path -LiteralPath $RepoRoot).Path
    Set-Location -LiteralPath $Repo

    # Remove inherited config overrides only for this invocation; restore finally.
    $Pattern = '^(GIT_|PIP_|WEB_|TCP_|AUTH_|DEVELOPER_|FLASK_|BACKEND_|PYTHON)'
    $EnvIsolated = $true
    foreach ($Item in @(Get-ChildItem Env: | Where-Object { $_.Name -match $Pattern })) {
        $SavedEnv[$Item.Name] = $Item.Value
        Remove-Item -LiteralPath ('Env:' + $Item.Name)
    }
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:PYTHONUTF8 = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    $env:PIP_CONFIG_FILE = 'NUL'
    $env:PIP_DISABLE_PIP_VERSION_CHECK = '1'

    $Top = & $Git rev-parse --show-toplevel
    Check-Native 'repo root'
    if ((Resolve-Path -LiteralPath $Top).Path -ne $Repo) { throw 'Open original repo root' }
    $Origin = & $Git remote get-url origin
    Check-Native 'origin'
    if ($Origin -notmatch '^(https://github\.com/|git@github\.com:|ssh://git@github\.com/)NLight41/TCP-IP_homework(\.git)?$') {
        throw 'Unexpected origin; verify privately'
    }
    & $Git fetch --no-tags origin refs/heads/dev/frontend
    Check-Native 'fetch'
    & $Git merge-base --is-ancestor $Target FETCH_HEAD
    Check-Native 'fixed target'
    $Parent = Split-Path -Parent $Repo
    $Stamp = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + ([Guid]::NewGuid().ToString('N').Substring(0,8))
    $Work = Join-Path $Parent "TCP-IP-LOCAL-004A-$Stamp"
    $Venv = Join-Path $Parent "TCP-IP-LOCAL-004A-venv-$Stamp"
    $Evidence = Join-Path $Parent "TCP-IP-LOCAL-004A-evidence-$Stamp"
    foreach ($Path in @($Work,$Venv,$Evidence)) {
        if (Test-Path -LiteralPath $Path) { throw 'Refusing existing path' }
    }
    New-Item -ItemType Directory -Path $Evidence | Out-Null
    & $Git worktree add --detach $Work $Target
    Check-Native 'worktree'
    Set-Location -LiteralPath $Work
    $Head = & $Git rev-parse HEAD
    Check-Native 'HEAD'
    $Dirty = & $Git status --porcelain
    Check-Native 'status'
    if ($Head -ne $Target -or $Dirty) { throw 'Fixed worktree identity failed' }
    $Done += 'A01'

    $Stage = 'A02'
    & $Python -c "import sys,platform; assert sys.version_info[:2] == (3,13) and platform.machine().lower() in ('amd64','x86_64') and sys.maxsize > 2**32; print(sys.version)"
    Check-Native 'Python 3.13 x64'
    & $Python -m venv $Venv
    Check-Native 'venv'
    $Py = (Resolve-Path -LiteralPath (Join-Path $Venv 'Scripts\python.exe')).Path
    Run-Step 'A02-install' @('-m','pip','install','--require-hashes','--only-binary=:all:','--index-url','https://pypi.org/simple','--no-cache-dir','-r','client/locks/d2-r1/windows/test.lock') 300
    Run-Step 'A02-pip-check' @('-m','pip','check')
    Run-Step 'A02-versions' @('-m','pip','list','--format=json')
    $Done += 'A02'

    $Stage = 'A03'
    Run-Step 'A03-preflight' @('-m','client.preflight','--mode','simulation')
    $Pre = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Evidence 'A03-preflight.stdout') | ConvertFrom-Json
    if ($Pre.status -ne 'PASS_LIMITED' -or $Pre.formal_admission -ne $false) { throw 'Preflight report mismatch' }
    $Done += 'A03'

    $Stage = 'A04'
    $CaptureDir = Join-Path $Evidence 'preflight-capture'
    Run-Step 'A04-capture' @('-m','client.deployment_evidence','capture','--mode','simulation','--output',$CaptureDir,'--git-executable',$Git)
    $Capture = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Evidence 'A04-capture.stdout') | ConvertFrom-Json
    if ($Capture.status -ne 'CAPTURED' -or $Capture.integrity -ne 'MATCH' -or
        $Capture.tracked_state -ne 'CLEAN_TRACKED' -or $Capture.preflight_status -ne 'PASS_LIMITED' -or
        $Capture.formal_admission -ne $false -or $Capture.manifest_sha256 -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Capture receipt mismatch'
    }
    $Receipt = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $CaptureDir 'manifest.json')).Hash.ToLowerInvariant()
    if ($Receipt -cne $Capture.manifest_sha256) { throw 'Manifest digest mismatch' }
    $Manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $CaptureDir 'manifest.json') | ConvertFrom-Json
    if ($Manifest.source.head -ne $Target) { throw 'Manifest source SHA mismatch' }
    $ReceiptPath = Join-Path $Evidence 'receipt.txt'
    $Stream = [IO.File]::Open($ReceiptPath,[IO.FileMode]::CreateNew)
    try {
        $Bytes = [Text.Encoding]::ASCII.GetBytes($Receipt + "`n")
        $Stream.Write($Bytes,0,$Bytes.Length)
    } finally { $Stream.Dispose() }
    Run-Step 'A04-verify' @('-m','client.deployment_evidence','verify','--output',$CaptureDir,'--manifest-sha256',$Receipt)
    $Verify = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Evidence 'A04-verify.stdout') | ConvertFrom-Json
    if ($Verify.status -ne 'VERIFIED' -or $Verify.integrity -ne 'MATCH' -or $Verify.formal_admission -ne $false) { throw 'Verify mismatch' }
    $Done += 'A04'

    $Stage = 'A05'
    Run-Step 'A05-launcher' @('-m','client.demo_launcher','--port','0','--check-only') 90
    $Records = @(Get-Content -Encoding UTF8 -LiteralPath (Join-Path $Evidence 'A05-launcher.stdout') |
        Where-Object { $_ -like 'DEMO_LAUNCH *' } |
        ForEach-Object { ($_ -replace '^DEMO_LAUNCH ','') | ConvertFrom-Json })
    if ($Records.Count -ne 2 -or $Records[0].status -ne 'LIVE' -or
        $Records[1].status -ne 'STOPPED' -or $Records[1].check_only -ne $true -or
        $Records[0].formal_admission -ne $false -or $Records[1].formal_admission -ne $false) {
        throw 'Launcher record mismatch'
    }
    $Done += 'A05'

    $Stage = 'A06'
    $Head = & $Git rev-parse HEAD
    Check-Native 'final HEAD'
    $Dirty = & $Git status --porcelain
    Check-Native 'final status'
    if ($Head -ne $Target -or $Dirty) { throw 'Final worktree identity failed' }
    $Done += 'A06'
    $Result = 'PASS_LIMITED'
} catch {
    # Raw failure details can contain private paths; keep local.
    Write-Warning "LOCAL-004-A stopped at $Stage. Inspect local logs and error: $($_.Exception.Message)"
} finally {
    Set-Location $OldLocation
    if ($EnvIsolated) {
        foreach ($Item in @(Get-ChildItem Env: | Where-Object { $_.Name -match '^(GIT_|PIP_|WEB_|TCP_|AUTH_|DEVELOPER_|FLASK_|BACKEND_|PYTHON)' })) {
            Remove-Item -LiteralPath ('Env:' + $Item.Name)
        }
        foreach ($Key in $SavedEnv.Keys) { Set-Item -LiteralPath ('Env:' + $Key) -Value $SavedEnv[$Key] }
    }
}
$Summary = [ordered]@{task='LOCAL-004-A'; target=$Target; status=$Result; completed=@($Done); last_stage=$Stage; manual='NOT_RUN'; formal_admission=$false}
$Json = $Summary | ConvertTo-Json -Compress
if ($Evidence -and (Test-Path -LiteralPath $Evidence -PathType Container)) {
    try {
        $Stream = [IO.File]::Open((Join-Path $Evidence 'local004a-summary.json'),[IO.FileMode]::CreateNew)
        try {
            $Bytes = [Text.Encoding]::UTF8.GetBytes($Json)
            $Stream.Write($Bytes,0,$Bytes.Length)
        } finally { $Stream.Dispose() }
    } catch {
        $Result = 'INCOMPLETE'
        $Summary.status = $Result
        $Json = $Summary | ConvertTo-Json -Compress
        Write-Warning 'Summary persistence failed; keep original evidence'
    }
}
Write-Host "LOCAL004A_JSON $Json"
if ($Evidence) { Write-Host "Evidence (private): $Evidence" }
if ($Result -eq 'PASS_LIMITED') {
    Write-Host "Manual (new dedicated PowerShell):"
    Write-Host "Set-Location -LiteralPath '$($Work.Replace("'","''"))'"
    Write-Host "& '$($Py.Replace("'","''"))' -m client.demo_launcher --port 5001"
    exit 0
}
exit 2
