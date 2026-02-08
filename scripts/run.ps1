param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

# Resolve repo root as the parent of this scripts folder
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = "python"

# Prefer root venv if present
$RootVenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (Test-Path $RootVenvPython) {
    $PythonExe = $RootVenvPython
}

Push-Location $RepoRoot
try {
    # Forward all args to unified modular CLI
    & $PythonExe -m magic_agent @Args
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
