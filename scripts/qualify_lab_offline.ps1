[CmdletBinding()]
param(
    [string]$ModelsDir = (Join-Path $env:USERPROFILE '.ollama\models')
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.stage7-venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'The existing .stage7-venv is required. This script performs no installation.'
}
$results = Join-Path $repo ('.cache\stage9-offline-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $results | Out-Null
Write-Host "Saving qualification evidence to $results"
$oldNativePreference = $PSNativeCommandUseErrorActionPreference
try {
    $PSNativeCommandUseErrorActionPreference = $false
    # Windows PowerShell 5.1 treats redirected native stderr as an error record.
    $ErrorActionPreference = 'Continue'
    & $python -I (Join-Path $PSScriptRoot 'qualify_lab_offline.py') --models-dir $ModelsDir --output-dir $results 2>&1 |
        Tee-Object -FilePath (Join-Path $results 'console.log')
    $probeExitCode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
} finally {
    $PSNativeCommandUseErrorActionPreference = $oldNativePreference
    $ErrorActionPreference = 'Stop'
}
Write-Host "Results folder: $results"
if ($probeExitCode -ne 0) {
    Write-Host 'Qualification did not pass. Keep the results folder for review.'
}
exit $probeExitCode
