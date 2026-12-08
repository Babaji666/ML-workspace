param(
    [Parameter(Mandatory)][string]$StableRoot,
    [Parameter(Mandatory)][string]$Workspace
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $StableRoot).Path
$target = (Resolve-Path -LiteralPath $Workspace).Path
$branch = git -C $root branch --show-current
$head = git -C $root rev-parse HEAD
if ($LASTEXITCODE -or $branch -ne 'main' -or $head -ne 'e2efaf9bbd23c7a683b477784b4d9ceada81c1b0') {
    throw 'Expected the frozen RC6 main checkout.'
}
git -C $root diff --quiet HEAD -- src/ml_workspace
if ($LASTEXITCODE) { throw 'Stable source differs from the frozen checkpoint.' }
if ($target -match '[/\\]owner-review([/\\]|$)') { throw 'Use the explicit stable workspace path.' }
if (Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue) {
    throw 'Port 8000 already has a listener. Leave the existing server running.'
}
$python = Join-Path $root '.venv/Scripts/python.exe'
$verify = 'import sys, pathlib, ml_workspace, importlib.metadata as m; assert pathlib.Path(ml_workspace.__file__).resolve().parent == pathlib.Path(sys.argv[1]).resolve(); print("Stable editable distribution metadata:", m.version("ml-workspace-local"))'
& $python -I -c $verify (Join-Path $root 'src/ml_workspace')
if ($LASTEXITCODE) { throw 'Stable interpreter failed source verification.' }
& (Join-Path $root '.venv/Scripts/mlw.exe') serve --workspace $target --port 8000
exit $LASTEXITCODE
