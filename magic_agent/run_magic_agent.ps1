
# User-defined command and arguments
param(
    [Parameter(Position = 0)]
    [string]$UserCommand,
    [Parameter(Position = 1)]
    [string[]]$UserArgs
)

# Repo root (parent folder that contains magic_agent/)
$RepoRoot = "C:\Users\User\Desktop\VS Work\Fun Stuff"
# Prefer root .venv first (known-good), then magic_agent/.venv, else system python
$RootVenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$AgentVenvPython = Join-Path $RepoRoot "magic_agent\.venv\Scripts\python.exe"

if (Test-Path $RootVenvPython) {
    $PythonExe = $RootVenvPython
    Write-Host "Using root venv: $PythonExe" -ForegroundColor Green
}
Write-Host "[DEPRECATED] Use scripts\\run.ps1 for menu and python -m magic_agent for commands." -ForegroundColor Yellow
& "$PSScriptRoot\..\scripts\run.ps1" @args
exit $LASTEXITCODE
}
"32" {
    $UserCommand = "ingest-airtable-rules"
    $UserArgs = @()
    $table = Read-Host "Airtable table name (default MTG_Rules_Glossary)"
    if ($table) { $UserArgs += "--table"; $UserArgs += $table }
    $view = Read-Host "Airtable view (optional)"; if ($view) { $UserArgs += "--view"; $UserArgs += $view }
    $fields = Read-Host "Fields (comma-separated, optional e.g., Title,Text,Section,Tags)"; if ($fields) { $UserArgs += "--fields"; $UserArgs += $fields }
    $textField = Read-Host "Text field to ingest (default Text)"; if ($textField) { $UserArgs += "--text-field"; $UserArgs += $textField }
    $UserArgs += "--index-name"; $UserArgs += "rules"
}
"33" {
    $UserCommand = "ask"
    $q = Read-Host "Enter your rules question"
    $boost = Read-Host "Boost terms (comma-separated, optional e.g., priority,state-based actions,layers)"
    $reqTags = Read-Host "Require tags (AND, optional e.g., state-based actions,players)"
    $reqAnyTags = Read-Host "Require ANY tags (OR, optional e.g., layers,priority)"
    $UserArgs = @()
    if ($q) { $UserArgs += $q }
    $UserArgs += "--index-name"; $UserArgs += "rules"
    if ($boost) { $UserArgs += "--boost-terms"; $UserArgs += $boost }
    if ($reqTags) { $UserArgs += "--require-tags"; $UserArgs += $reqTags }
    if ($reqAnyTags) { $UserArgs += "--require-any-tags"; $UserArgs += $reqAnyTags }
}
"34" {
    $UserCommand = "check-commander-card"
    $cmdName = Read-Host "Commander name (or leave blank to use ID)"
    $cmdId = $null
    if (-not $cmdName) { $cmdId = Read-Host "Commander Scryfall ID" }
    $cardName = Read-Host "Card name (or leave blank to use ID)"
    $cardId = $null
    if (-not $cardName) { $cardId = Read-Host "Card Scryfall ID" }
    $UserArgs = @()
    if ($cmdName) { $UserArgs += "--commander-name"; $UserArgs += $cmdName }
    if ($cmdId) { $UserArgs += "--commander-id"; $UserArgs += $cmdId }
    if ($cardName) { $UserArgs += "--card-name"; $UserArgs += $cardName }
    if ($cardId) { $UserArgs += "--card-id"; $UserArgs += $cardId }
    $UserArgs += "--rules-index"; $UserArgs += "rules"
}
"35" {
    $UserCommand = "lookup-rule"
    $rid = Read-Host "Enter rule number (e.g., 903.4)"
    $UserArgs = @()
    if ($rid) { $UserArgs += $rid }
    $UserArgs += "--rules-index"; $UserArgs += "rules"
    $UserArgs += "--top-k"; $UserArgs += "3"
}
"36" {
    $UserCommand = "preset-rules-sba-combat"
    $UserArgs = @()
    $topk = Read-Host "Top-K (default 8; press Enter to keep)"; if ($topk) { $UserArgs += "--top-k"; $UserArgs += $topk }
}
"37" {
    $UserCommand = "ask-rules-two-pass"
    $UserArgs = @()
    $q = Read-Host "Enter your rules question"
    $tags = Read-Host "Tags (comma-separated e.g., 'state-based actions,combat damage')"
    $terms = Read-Host "Phrases/keywords (comma-separated e.g., 'lethal damage,deathtouch,trigger timing')"
    $rids = Read-Host "Prefer rule numbers (comma-separated e.g., '704.5,510.1') [optional]"
    $top1 = Read-Host "Top-K first pass (default 8)"; $top2 = Read-Host "Top-K second pass (default 6)"
    if ($q) { $UserArgs += "--prompt"; $UserArgs += $q }
    if ($tags) { $UserArgs += "--tags"; $UserArgs += $tags }
    if ($terms) { $UserArgs += "--terms"; $UserArgs += $terms }
    if ($rids) { $UserArgs += "--rule-ids"; $UserArgs += $rids }
    if ($top1) { $UserArgs += "--top-k-first"; $UserArgs += $top1 }
    if ($top2) { $UserArgs += "--top-k-second"; $UserArgs += $top2 }
}
"38" {
    $UserCommand = "quote-rule"
    $rid = Read-Host "Enter rule number (e.g., 102.1)"
    $section = Read-Host "Optional section to refine (e.g., 102)"
    $UserArgs = @()
    if ($rid) { $UserArgs += $rid }
    if ($section) { $UserArgs += "--section"; $UserArgs += $section }
    $UserArgs += "--rules-index"; $UserArgs += "rules"
}
"39" {
    $UserCommand = "chat-tools"
    $UserArgs = @()
}
"40" {
    $UserCommand = "chat-auto"
    $UserArgs = @()
}
"41" {
    # Call enrichment function directly to avoid Typer/Click construction issues
    Write-Host "Enriching Library.csv with Synergy (function call)..." -ForegroundColor Cyan
    & $PythonExe -c "import sys; sys.path.insert(0, r'$RepoRoot'); from magic_agent.cli import csv_enrich_synergy; csv_enrich_synergy(source=r'$RepoRoot\magic_agent\Library.csv', id_column='Scryfall ID', name_column='Card Name', output=None, limit=1000000)"
    Write-Host "Done: magic_agent\\Library_synergy.csv updated." -ForegroundColor Green
    $UserCommand = $null; $UserArgs = @(); continue
}
"42" {
    # Pipeline: enrich Library.csv → ingest collection → open chat-tools (with fallback)
    Write-Host "Enriching Library.csv with Synergy (function call)..." -ForegroundColor Cyan
    & $PythonExe -c "import sys; sys.path.insert(0, r'$RepoRoot'); from magic_agent.cli import csv_enrich_synergy; csv_enrich_synergy(source=r'$RepoRoot\magic_agent\Library.csv', id_column='Scryfall ID', name_column='Card Name', output=None, limit=1000000)"
    Write-Host "Ingesting collection index (function call)..." -ForegroundColor Cyan
    & $PythonExe -c "import sys; sys.path.insert(0, r'$RepoRoot'); from magic_agent.ingest import ingest; files,chunks = ingest(source=r'$RepoRoot\magic_agent\Library_synergy.csv', index_name='collection', use_scryfall=True, changed_only=True); print('ingested', files, 'files into', chunks, 'chunks')"
    Write-Host "Launching chat-tools (CLI)..." -ForegroundColor Cyan
    try {
        & $PythonExe -m magic_agent.cli chat-tools
    }
    catch {
        Write-Host "chat-tools failed to start; falling back to simple interactive chat." -ForegroundColor Yellow
        & $PythonExe -c "import sys; sys.path.insert(0, r'$RepoRoot'); from magic_agent.agent import ask_agent; print('Simple Chat — type exit to quit');
q='';
import builtins
while True:
    try:
        q = input('You: ')
    except Exception:
        break
    if not q or q.strip().lower() in {'exit','quit'}:
        break
    res = ask_agent(q, index_name='collection')
    print('Agent:', res.get('answer',''))"
    }
    $UserCommand = $null; $UserArgs = @(); continue
}
default { Write-Host "Unknown choice." -ForegroundColor Red; continue }
}
}
elseif ($UserCommand -eq "show-config") {
    & $PythonExe -m magic_agent.check_env
    $UserCommand = $null; $UserArgs = @(); continue
}
elseif ($UserCommand -eq "deck-fix-ezuri") {
    $UserCommand = "deck-fix"
    $UserArgs = @(
        "--commander-name", "Ezuri, Claw of Progress",
        "--deck-text", "magic_agent\deck_ezuri_moxfield.txt",
        "--avoid-tags", "auras,tribal",
        "--budget-per-card", "4",
        "--total-budget", "120",
        "--curve-preset", "custom",
        "--curve-preset-file", "magic_agent\data\curve_presets.json",
        "--export-moxfield", "magic_agent\deck_ezuri_fixed_mox.txt",
        "--export-archidekt", "magic_agent\deck_ezuri_fixed_arch.csv",
        "--output", "magic_agent\deck_ezuri_fixed.csv"
    )
}
elseif ($UserCommand -eq "build-deck-ezuri") {
    $UserCommand = "build-deck"
    $UserArgs = @(
        "--commander-name", "Ezuri, Claw of Progress",
        "--library-csv", "magic_agent\archidekt-collection-export-2025-12-22_synergy.csv",
        "--avoid-tags", "auras,tribal",
        "--budget-per-card", "4",
        "--total-budget", "120",
        "--curve-preset", "ezuri",
        "--curve-preset-file", "magic_agent\data\curve_presets.json",
        "--export-moxfield", "magic_agent\deck_ezuri_mox.txt",
        "--export-archidekt", "magic_agent\deck_ezuri_archidekt.csv",
        "--output", "magic_agent\deck_ezuri.csv"
    )
}
elseif ($UserCommand -eq "deck-fix-simic") {
    $UserCommand = "deck-fix"
    $UserArgs = @(
        "--commander-name", "Adrix and Nev, Twincasters",
        "--deck-csv", "magic_agent\deck_simic_ascendancy.csv",
        "--avoid-tags", "auras,tribal",
        "--budget-per-card", "4",
        "--total-budget", "120",
        "--curve-preset", "custom",
        "--curve-preset-file", "magic_agent\data\curve_presets.json",
        "--export-moxfield", "magic_agent\deck_simic_ascendancy_fixed_mox.txt",
        "--export-archidekt", "magic_agent\deck_simic_ascendancy_fixed_arch.csv",
        "--output", "magic_agent\deck_simic_ascendancy_fixed.csv"
    )
}
elseif ($UserCommand -eq "build-deck-simic") {
    $UserCommand = "build-deck"
    $UserArgs = @(
        "--commander-name", "Adrix and Nev, Twincasters",
        "--library-csv", "magic_agent\archidekt-collection-export-2025-12-22_synergy.csv",
        "--avoid-tags", "auras,tribal",
        "--budget-per-card", "4",
        "--total-budget", "120",
        "--curve-preset", "simic_ascendancy",
        "--curve-preset-file", "magic_agent\data\curve_presets.json",
        "--export-moxfield", "magic_agent\deck_simic_ascendancy_mox.txt",
        "--export-archidekt", "magic_agent\deck_simic_ascendancy_archidekt.csv",
        "--output", "magic_agent\deck_simic_ascendancy.csv"
    )
}
elseif ($UserCommand -eq "deck-fix-csv") {
    $csvPath = $null
    $commander = $null
    if ($UserArgs -and $UserArgs.Length -ge 1) { $csvPath = $UserArgs[0] }
    if ($UserArgs -and $UserArgs.Length -ge 2) { $commander = $UserArgs[1] }
    if (-not $csvPath) { $csvPath = Read-Host "Enter deck CSV path" }
    if (-not $commander) { $commander = Read-Host "Enter commander name" }
    $baseName = [System.IO.Path]::GetFileNameWithoutExtension($csvPath)
    $UserCommand = "deck-fix"
    $UserArgs = @(
        "--commander-name", $commander,
        "--deck-csv", $csvPath,
        "--avoid-tags", "auras,tribal",
        "--budget-per-card", "4",
        "--total-budget", "120",
        "--curve-preset", "custom",
        "--curve-preset-file", "magic_agent\data\curve_presets.json",
        "--export-moxfield", "magic_agent\${baseName}_fixed_mox.txt",
        "--export-archidekt", "magic_agent\${baseName}_fixed_arch.csv",
        "--output", "magic_agent\${baseName}_fixed.csv"
    )
}
elseif ($UserCommand -eq "deck-check-csv") {
    $csvPath = $null
    if ($UserArgs -and $UserArgs.Length -ge 1) { $csvPath = $UserArgs[0] }
    if (-not $csvPath) { $csvPath = Read-Host "Enter deck CSV path" }
    $commander = $null
    if ($UserArgs -and $UserArgs.Length -ge 2) { $commander = $UserArgs[1] }
    if (-not $commander) { $commander = Read-Host "Enter commander name (optional)" }
    $UserCommand = "deck-check"
    $UserArgs = @()
    $UserArgs += "--deck-csv"; $UserArgs += $csvPath
    if ($commander) { $UserArgs += "--commander-name"; $UserArgs += $commander }
}
elseif ($UserCommand -eq "deck-check-test") {
    $manifestPath = Join-Path $RepoRoot "magic_agent/test_decks/test_decks.json"
    if (-not (Test-Path $manifestPath)) { Write-Host "Missing test deck manifest at $manifestPath" -ForegroundColor Red; exit 1 }
    $manifest = Get-Content -Raw -Path $manifestPath | ConvertFrom-Json
    $key = $null
    if ($UserArgs -and $UserArgs.Length -ge 1) { $key = $UserArgs[0] }
    if (-not $key) {
        Write-Host "Provide a test deck key. Available:" -ForegroundColor Cyan
        $manifest | Get-Member -MemberType NoteProperty | Select-Object -ExpandProperty Name | ForEach-Object { Write-Host "  - $_" }
        $key = Read-Host "Enter test deck key"
    }
    if (-not $manifest.$key) { Write-Host "Invalid key: $key" -ForegroundColor Red; exit 1 }
    $deck = $manifest.$key
    $UserCommand = "deck-check"
    $UserArgs = @()
    if ($deck.type -eq "csv") { $UserArgs += "--deck-csv"; $UserArgs += $deck.path }
    elseif ($deck.type -eq "text") { $UserArgs += "--deck-text"; $UserArgs += $deck.path }
    if ($deck.commander) { $UserArgs += "--commander-name"; $UserArgs += $deck.commander }
}

# Handle direct command execution after menu
if ($UserCommand -eq "chat-deck") {
    # Pass through to Typer; fully interactive
    & $PythonExe -m magic_agent.cli chat-deck
    $UserCommand = $null; $UserArgs = @(); continue
}
elseif ($UserCommand -eq "scryfall-web") {
    $id = $null
    $name = $null
    if ($UserArgs -and $UserArgs.Length -ge 1) { $id = $UserArgs[0] }
    if ($UserArgs -and $UserArgs.Length -ge 2) { $name = $UserArgs[1] }
    if (-not $id -and -not $name) {
        $id = Read-Host "Enter Scryfall ID (leave blank to use name)"
        if (-not $id) { $name = Read-Host "Enter card name" }
    }
    $json = & $PythonExe -m magic_agent.cli scryfall-lookup $(if ($id) { "--scryfall-id"; $id } else { "--name"; $name })
    if (-not $json) { Write-Host "Card not found." -ForegroundColor Red; $UserCommand = $null; $UserArgs = @(); continue }
    $obj = $null
    try { $obj = $json | ConvertFrom-Json } catch { Write-Host "Failed to parse card info." -ForegroundColor Red; $UserCommand = $null; $UserArgs = @(); continue }
    if ($obj.scryfall_uri) {
        Write-Host "Opening: $($obj.scryfall_uri)" -ForegroundColor Cyan
        Start-Process $obj.scryfall_uri
    }
    else {
        Write-Host "No Scryfall web URL found for this card." -ForegroundColor Red
    }
    $UserCommand = $null; $UserArgs = @(); continue
}
# Route do-ingest through module to avoid Typer/Click flag issues
elseif ($UserCommand -eq "do-ingest") {
    # Use Typer CLI now that Click/Typer are pinned
    & $PythonExe -m magic_agent.cli do-ingest @UserArgs
    $UserCommand = $null; $UserArgs = @(); continue
}
elseif ($UserCommand -eq "reset-vectorstore") {
    # Optional first arg: index name
    $IndexName = $null
    if ($UserArgs -and $UserArgs.Length -ge 1) { $IndexName = $UserArgs[0] }
    if ($IndexName) {
        & $PythonExe -c "from magic_agent.store import reset_store; reset_store('$IndexName')" 
    }
    else {
        & $PythonExe -c "from magic_agent.store import reset_store; reset_store()" 
    }
    Write-Host "Vector store cleared. Re-run do-ingest to rebuild with current provider." -ForegroundColor Cyan
    $UserCommand = $null; $UserArgs = @(); continue
}
else {
    # Execute CLI with passthrough args
    & $PythonExe -m magic_agent.cli $UserCommand @UserArgs
    $UserCommand = $null; $UserArgs = @(); continue
}
}
}
finally {
    Pop-Location
}
