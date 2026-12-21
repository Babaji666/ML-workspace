param(
    [ValidateSet('Start', 'Stop', 'Refresh', 'Inspect', 'Recover', 'Open')][string]$Action = 'Start',
    [string]$Runtime,
    [string]$RollbackRuntime,
    [string]$Models
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$branch = git -C $root branch --show-current
if ($LASTEXITCODE -or $branch -ne 'development/stage-7') {
    throw 'Use the development/stage-7 checkout.'
}
$refs = @(git -C $root rev-parse main 'v0.2.0rc6^{}' origin/main)
if ($LASTEXITCODE -or $refs.Count -ne 3 -or ($refs | Where-Object { $_ -ne 'e2efaf9bbd23c7a683b477784b4d9ceada81c1b0' })) {
    throw 'Unexpected change to a frozen reference.'
}
$review = Join-Path $root '.cache/owner-review'
$python = Join-Path $root '.stage7-venv/Scripts/python.exe'
$manager = Join-Path $PSScriptRoot 'owner_switch.py'
$arguments = @($Action.ToLowerInvariant(), $review, '8010')
if ($Action -in @('Start', 'Refresh', 'Recover')) {
    if (!$Runtime) { throw 'Specify the verified runtime directory with -Runtime.' }
    $arguments += $Runtime
}
if ($Action -eq 'Refresh') {
    if (!$RollbackRuntime) { throw 'Specify the verified previous runtime with -RollbackRuntime.' }
    $arguments += $RollbackRuntime
}
if ($Models) {
    if ($Action -notin @('Start', 'Refresh')) { throw '-Models applies to Start and Refresh.' }
    $arguments += @('--models', $Models)
}
& $python -IB $manager @arguments
exit $LASTEXITCODE
