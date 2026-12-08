param([switch]$Background, [switch]$Stop)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.stage7-venv/Scripts/python.exe'
$review = Join-Path $root '.cache/owner-review'
$workspace = Join-Path $review 'workspace'
$runner = Join-Path $PSScriptRoot 'owner_review.py'
$branch = git -C $root branch --show-current
if ($LASTEXITCODE -or $branch -ne 'development/stage-7') { throw 'Use the development/stage-7 checkout.' }
if ($Stop) {
    if (!(Test-Path -LiteralPath (Join-Path $review 'active.json'))) { throw 'No managed background launch is recorded.' }
    $active = Get-Content -LiteralPath (Join-Path $review 'active.json') -Raw | ConvertFrom-Json
    if ($active.token -notmatch '^[0-9a-f]{32}$') { throw 'Invalid owner-review launch record.' }
    New-Item -ItemType File -Path (Join-Path $review "stop-$($active.token)") -Force | Out-Null
    return
}
if (!(Test-Path -LiteralPath $python)) { throw 'The verified Stage 7 interpreter is missing.' }
$commit = git -C $root rev-parse HEAD
git -C $root diff --quiet HEAD -- src/ml_workspace pyproject.toml uv.lock frontend/src frontend/package-lock.json
if ($LASTEXITCODE) { throw 'Backend, frontend or build inputs differ from the committed checkout.' }
if (git -C $root ls-files --others --exclude-standard -- src/ml_workspace frontend/src) {
    throw 'Untracked source or assets in the development checkout.'
}
$listener = Get-NetTCPConnection -State Listen -LocalPort 8010 -ErrorAction SilentlyContinue
if ($listener) { throw 'Port 8010 is occupied. Inspect the existing listener before starting.' }
New-Item -ItemType Directory -Path $review -Force | Out-Null
if ((Get-Item -LiteralPath $review -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Review directory is redirected.' }
if (!$Background) {
    & $python -I $runner $root $workspace $commit
    exit $LASTEXITCODE
}
Start-Process -FilePath $python -ArgumentList @('-I', ('"{0}"' -f $runner), ('"{0}"' -f $root), ('"{0}"' -f $workspace), $commit, '--managed') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $review 'server.log') -RedirectStandardError (Join-Path $review 'server-error.log')
