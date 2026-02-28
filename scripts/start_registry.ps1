$python = Join-Path $PSScriptRoot "..\.venv\bin\python.exe"
$runScript = Join-Path $PSScriptRoot "run_registry.py"
& $python $runScript
