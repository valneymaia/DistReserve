param(
  [int]$limit = 15
)

$python = Join-Path $PSScriptRoot "..\.venv\bin\python.exe"
& $python .\scripts\show_conflicts.py --limit $limit
