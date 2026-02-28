param(
  [int]$timeout = 90,
  [double]$interval = 1.5,
  [switch]$killPrimary
)

if ($killPrimary) {
  $conn = Get-NetTCPConnection -LocalPort 9100 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($null -ne $conn) {
    Write-Host "Derrubando primário (PID=$($conn.OwningProcess), porta 9100)..."
    Stop-Process -Id $conn.OwningProcess -Force
    Start-Sleep -Seconds 1
  } else {
    Write-Host "Primário não encontrado na porta 9100; seguindo monitoramento..."
  }
}

$python = Join-Path $PSScriptRoot "..\.venv\bin\python.exe"
$runScript = Join-Path $PSScriptRoot "monitor_failover.py"
& $python $runScript --timeout $timeout --interval $interval
