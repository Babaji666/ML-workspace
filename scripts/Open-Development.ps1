$ErrorActionPreference = 'Stop'
$review = Join-Path (Split-Path -Parent $PSScriptRoot) '.cache\owner-review'
$log = Join-Path $review 'desktop-launch.log'
try {
    $result = & "$PSScriptRoot\Start-OwnerReview.ps1" -Action Open 2>> $log
    if ($LASTEXITCODE -ne 0 -or "$result" -notmatch '^[1-9][0-9]*$') {
        throw 'The managed dashboard could not be verified.'
    }
    Start-Process 'http://127.0.0.1:8010/'
    Add-Content -LiteralPath $log -Value "$(Get-Date -Format o) Opened verified PID $result"
} catch {
    $message = "$($_.Exception.Message) Check port 8010 and the managed launch record. See $log"
    Add-Content -LiteralPath $log -Value "$(Get-Date -Format o) $message" -ErrorAction SilentlyContinue
    (New-Object -ComObject WScript.Shell).Popup($message, 0, 'ML Workspace - Development', 16)
    exit 1
}
