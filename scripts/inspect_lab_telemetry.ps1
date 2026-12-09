[CmdletBinding()]
param()

# Read-only inventory. No audit, capture, firewall, network, or resolver settings change.
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)

function Get-CommandStatus([string]$Executable, [string[]]$Arguments) {
    $previous = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $lines = @(& $Executable @Arguments 2>&1 | ForEach-Object { $_.ToString() })
        [pscustomobject]@{ exit_code = $LASTEXITCODE; output = ($lines -join "`n") }
    } finally {
        $ErrorActionPreference = $previous
    }
}

function Get-Fields([string]$Provider, [int[]]$Ids) {
    @((Get-WinEvent -ListProvider $Provider).Events |
        Where-Object Id -In $Ids | ForEach-Object {
            $template = [xml]$_.Template
            [pscustomobject]@{ id = $_.Id; version = $_.Version; fields = @($template.template.data.name) }
        })
}

$inventory = [ordered]@{
    elevated = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    os_build = [Environment]::OSVersion.Version.ToString()
    pktmon_status = Get-CommandStatus pktmon.exe @('status')
    pktmon_filters = Get-CommandStatus pktmon.exe @('filter', 'list')
    wfp_connection_audit = Get-CommandStatus auditpol.exe @(
        '/get', '/subcategory:{0CCE9226-69AE-11D9-BED3-505054503030}', '/r'
    )
    wfp_fields = @(Get-Fields 'Microsoft-Windows-Security-Auditing' @(5157, 5152))
    dns_fields = @(Get-Fields 'Microsoft-Windows-DNS-Client' @(
        3006, 3008, 3010, 3011, 3018, 3020, 8043, 8044, 60101, 60102
    ))
}

try {
    $doh = @(Get-DnsClientDohServerAddress)
    $inventory['doh_inventory'] = @{
        entries = $doh.Count
        auto_upgrade_entries = @($doh | Where-Object AutoUpgrade -eq $true).Count
        effective_transport_proven = $false
    }
} catch {
    $inventory['doh_inventory'] = @{ unavailable = $_.Exception.Message }
}

$inventory['qualification'] = 'inventory only; no packets or telemetry continuity tested'
[pscustomobject]$inventory | ConvertTo-Json -Depth 6
