Write-Host "[DEPRECATED] Use scripts\\gen_tree.py to generate docs/system-tree.md" -ForegroundColor Yellow
& "$PSScriptRoot\..\scripts\run.ps1" --help
exit $LASTEXITCODE