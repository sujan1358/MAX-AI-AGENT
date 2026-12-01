<#
.SYNOPSIS
    Cleanly stop local AI Kingdom Backend (8010), MAX API (8000), and Web GUI (5173).
#>
foreach ($port in @(8000, 8010, 5173)) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}
Write-Host "Stopped MAX & AI Kingdom local servers (ports 8000, 8010, 5173)." -ForegroundColor Yellow
