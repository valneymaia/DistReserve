param(
  [int]$limit = 15
)

$python = Join-Path $PSScriptRoot "..\.venv\bin\python.exe"
$runScript = Join-Path $PSScriptRoot "show_conflicts.py"
& $python $runScript --limit $limit
