Write-Host "[DEPRECATED] Presets moved under scripts and CLI subcommands." -ForegroundColor Yellow
Write-Host "Use: scripts\\run.ps1 <command> [args] or python -m magic_agent ..." -ForegroundColor Yellow
exit 0

$DeckPresets = @{
    "ezuri_build" = @{
        Command = "build-deck"
        Args = @(
            "--commander-name","Ezuri, Claw of Progress",
            "--library-csv","magic_agent\archidekt-collection-export-2025-12-22_synergy.csv",
            "--avoid-tags","auras,tribal",
            "--budget-per-card","4",
            "--total-budget","120",
            "--curve-preset","ezuri",
            "--curve-preset-file","magic_agent\data\curve_presets.json",
            "--export-moxfield","magic_agent\deck_ezuri_mox.txt",
            "--export-archidekt","magic_agent\deck_ezuri_archidekt.csv",
            "--output","magic_agent\deck_ezuri.csv"
        )
    }
    "ezuri_fix" = @{
        Command = "deck-fix"
        Args = @(
            "--commander-name","Ezuri, Claw of Progress",
            "--deck-text","magic_agent\deck_ezuri_moxfield.txt",
            "--avoid-tags","auras,tribal",
            "--budget-per-card","4",
            "--total-budget","120",
            "--curve-preset","custom",
            "--curve-preset-file","magic_agent\data\curve_presets.json",
            "--export-moxfield","magic_agent\deck_ezuri_fixed_mox.txt",
            "--export-archidekt","magic_agent\deck_ezuri_fixed_arch.csv",
            "--output","magic_agent\deck_ezuri_fixed.csv"
        )
    }
    "simic_build" = @{
        Command = "build-deck"
        Args = @(
            "--commander-name","Adrix and Nev, Twincasters",
            "--library-csv","magic_agent\archidekt-collection-export-2025-12-22_synergy.csv",
            "--avoid-tags","auras,tribal",
            "--budget-per-card","4",
            "--total-budget","120",
            "--curve-preset","simic_ascendancy",
            "--curve-preset-file","magic_agent\data\curve_presets.json",
            "--export-moxfield","magic_agent\deck_simic_ascendancy_mox.txt",
            "--export-archidekt","magic_agent\deck_simic_ascendancy_archidekt.csv",
            "--output","magic_agent\deck_simic_ascendancy.csv"
        )
    }
    "simic_fix" = @{
        Command = "deck-fix"
        Args = @(
            "--commander-name","Adrix and Nev, Twincasters",
            "--deck-csv","magic_agent\deck_simic_ascendancy.csv",
            "--avoid-tags","auras,tribal",
            "--budget-per-card","4",
            "--total-budget","120",
            "--curve-preset","custom",
            "--curve-preset-file","magic_agent\data\curve_presets.json",
            "--export-moxfield","magic_agent\deck_simic_ascendancy_fixed_mox.txt",
            "--export-archidekt","magic_agent\deck_simic_ascendancy_fixed_arch.csv",
            "--output","magic_agent\deck_simic_ascendancy_fixed.csv"
        )
    }
}
