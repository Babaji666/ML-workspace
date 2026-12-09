[CmdletBinding(DefaultParameterSetName = 'Trial')]
param(
    [Parameter(ParameterSetName = 'Trial')]
    [string]$ModelsDir = (Join-Path $env:USERPROFILE '.ollama\models'),
    [Parameter(Mandatory, ParameterSetName = 'Rollback')]
    [string]$Rollback
)

$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Open PowerShell as administrator. No system policy was changed.'
}
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.stage7-venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'The existing checkout environment is required. No dependencies were installed.'
}
$bootstrap = 'import pathlib, runpy, sys; p = pathlib.Path(sys.argv.pop(1)); sys.path.insert(0, str(p.parent)); runpy.run_path(str(p), run_name=''__main__'')'
$probe = Join-Path $PSScriptRoot 'qualify_lab_isolation.py'
if ($PSCmdlet.ParameterSetName -eq 'Rollback') {
    & $python -I -c $bootstrap $probe --rollback (Resolve-Path -LiteralPath $Rollback).Path
    exit $LASTEXITCODE
}
$results = Join-Path $repo ('.cache\stage9-isolation-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $results | Out-Null
$log = Join-Path $results 'console.log'
"Isolation trial started at $([DateTimeOffset]::Now.ToString('o'))" |
    Set-Content -LiteralPath $log -Encoding UTF8
Write-Host "Results folder: $results"
$trialExit = 1
$previousNativePreference = $PSNativeCommandUseErrorActionPreference
try {
    $PSNativeCommandUseErrorActionPreference = $false
    $ErrorActionPreference = 'Continue'
    & $python -I -c $bootstrap $probe --models-dir $ModelsDir --output-dir $results 2>&1 |
        ForEach-Object {
            $line = $_.ToString()
            Add-Content -LiteralPath $log -Value $line -Encoding UTF8
            Write-Host $line
        }
    $trialExit = $LASTEXITCODE
} finally {
    $PSNativeCommandUseErrorActionPreference = $previousNativePreference
    $ErrorActionPreference = 'Stop'
    "Isolation trial ended at $([DateTimeOffset]::Now.ToString('o')) with exit code $trialExit" |
        Add-Content -LiteralPath $log -Encoding UTF8
}
Write-Host "Results folder: $results"
if ($trialExit -ne 0) {
    Write-Host "If cleanup is incomplete, rerun with -Rollback and this folder's rollback.json."
}
exit $trialExit
