$python = Join-Path $PSScriptRoot "..\.venv\bin\python.exe"
$runScript = Join-Path $PSScriptRoot "reset_conflicts.py"
& $python $runScript
