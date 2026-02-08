from __future__ import annotations

import csv
import re
from collections.abc import Callable
from typing import Any, TypedDict

import typer

from .utils import fetch_scryfall_card, search_scryfall, suggest_synergy_tags


# -----------------------
# Typed structures
# -----------------------
class Prices(TypedDict, total=False):
    usd: str | None
    usd_foil: str | None


class CardDict(TypedDict, total=False):
    id: str
    name: str
    type_line: str | None
    oracle_text: str | None
    prices: Prices
    color_identity: list[str]
    cmc: float | None
    scryfall_uri: str | None
    uri: str | None


class Columns(TypedDict):
    name_cols: list[str]
    types_cols: list[str]
    tags_cols: list[str]
    scry_cols: list[str]
    ci_cols: list[str]


class Helpers(TypedDict):
    get_col: Callable[[dict[str, Any], list[str]], str | None]
    row_ci_ok: Callable[[dict[str, Any]], bool]
    land_supports_ci: Callable[[dict[str, Any]], bool]


class OwnedSelectionResult(TypedDict):
    owned: dict[str, dict[str, Any]]
    owned_list: list[str]
    owned_reasons: dict[str, str]
    owned_buckets: dict[str, list[str]]
    syn_terms_flat: list[str]
    avoid_list: list[str]
    columns: Columns
    helpers: Helpers


def select_owned_cards(
    commander: dict[str, Any],
    library_csv: str,
    extra_library_csv: str | None,
    ci: list[str],
    ci_str: str,
    targets: dict[str, int],
    lands_gu_only: bool,
    avoid_tags: str | None,
    extra_terms: str | None,
    prefer_owned_analogs: bool,
) -> OwnedSelectionResult:
    """Merge libraries, pick owned cards by category, and derive synergy terms.

    Returns a dict with keys:
    - owned: Dict[name, row]
    - owned_list: List[name]
    - owned_reasons: Dict[name, reason]
    - owned_buckets: Dict[category, List[name]]
    - syn_terms_flat: List[str]
    - avoid_list: List[str]
    - columns: Dict[str, List[str]] for name/types/tags/scry/ci columns
    - helpers: Dict[str, callable] internal helper references
    """
    name_cols = ["Card Name", "Name"]
    types_cols = ["Card types", "Types"]
    tags_cols = ["Synergy", "Tags"]
    scry_cols = ["Scryfall ID", "ScryfallID", "ScryfallID "]
    ci_cols = ["Color identities", "Color Identity", "ColorIdentity", "Colors", "Identities"]

    def get_col(row: dict[str, Any], candidates: list[str]) -> str | None:
        for c in candidates:
            if c in row and row.get(c) is not None:
                val = str(row.get(c)).strip()
                if val:
                    return val
        return None

    # Read libraries
    owned: dict[str, dict[str, Any]] = {}
    lib_paths: list[str] = []
    for raw in [library_csv] + ([extra_library_csv] if extra_library_csv else []):
        if not raw:
            continue
        for p in [t.strip() for t in raw.split(",") if t.strip()]:
            lib_paths.append(p)
    read_any = False
    for lp in lib_paths:
        try:
            with open(lp, encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    nm = get_col(row, name_cols) or ""
                    if not nm:
                        continue
                    if nm in owned:
                        continue
                    owned[nm] = row
            read_any = True
        except FileNotFoundError:
            typer.echo(f"Library CSV not found: {lp}")
    if not read_any:
        typer.echo(
            "No library CSVs found; proceeding without owned cards (will suggest from Scryfall)."
        )

    def has_tag(row: dict[str, Any], tag: str) -> bool:
        syn = (get_col(row, tags_cols) or "").lower()
        return tag.lower() in syn

    def is_type(row: dict[str, Any], t: str) -> bool:
        types = (get_col(row, types_cols) or "").lower()
        return t.lower() in types

    def row_ci_ok(row: dict[str, Any]) -> bool:
        if not ci_str:
            return True

        def parse_ci(val: str) -> set[str]:
            if not val:
                return set()
            s = val.strip()
            syms = set(re.findall(r"[WUBRG]", s.upper()))
            if syms:
                return syms
            word_map = {"white": "W", "blue": "U", "black": "B", "red": "R", "green": "G"}
            words = re.split(r"[\s,\/+]", s.lower())
            out = set()
            for w in words:
                if w in word_map:
                    out.add(word_map[w])
            return out

        ci_col = get_col(owned.get(get_col(row, name_cols) or "", {}), ci_cols) or (
            get_col(row, ci_cols) or ""
        )
        if ci_col:
            row_ci = parse_ci(ci_col)
            if row_ci:
                return row_ci.issubset(set(ci))
        sid = get_col(row, scry_cols) or ""
        nm = get_col(row, name_cols)
        card = fetch_scryfall_card(scryfall_id=sid, name=nm)
        if not card:
            return False
        card_ci = card.get("color_identity") or []
        return set(card_ci).issubset(set(ci))

    def land_supports_ci(row: dict[str, Any]) -> bool:
        if not lands_gu_only:
            return True
        nm = get_col(row, name_cols) or ""
        sid = get_col(row, scry_cols) or None
        card = fetch_scryfall_card(scryfall_id=sid, name=nm)
        if not card:
            return True
        tline = (card.get("type_line") or "").lower()
        oracle = (card.get("oracle_text") or "").lower()
        if "forest" in tline or "island" in tline:
            return True
        if "add {g}" in oracle or "add {u}" in oracle:
            return True
        if "any color" in oracle:
            return True
        if nm.lower() in {"command tower", "path of ancestry"}:
            return True
        if nm.lower() in {
            "evolving wilds",
            "terramorphic expanse",
            "fabled passage",
            "prismatic vista",
        }:
            return True
        if "search your library for" in oracle and (
            "plains" in oracle or "mountain" in oracle or "swamp" in oracle
        ):
            if "forest" not in oracle and "island" not in oracle:
                return False
        return False

    avoid_list: list[str] = [
        t.strip().lower() for t in (avoid_tags.split(",") if avoid_tags else []) if t.strip()
    ]

    def avoids(row: dict[str, Any]) -> bool:
        if not avoid_list:
            return True
        blob = (get_col(row, tags_cols) or "") + " " + (get_col(row, types_cols) or "")
        b = blob.lower()
        return not any(a in b for a in avoid_list)

    def has_oracle_or_type(row: dict[str, Any], phrase: str) -> bool:
        nm = get_col(row, name_cols) or ""
        sid = get_col(row, scry_cols) or ""
        card = fetch_scryfall_card(scryfall_id=sid, name=nm)
        if not card:
            return False
        tl = (card.get("type_line") or "").lower()
        o = (card.get("oracle_text") or "").lower()
        p = phrase.lower()
        if p.startswith('o:"') and p.endswith('"'):
            return p[3:-1] in o
        if p.startswith("t:"):
            return p[2:] in tl
        return (p in o) or (p in tl)

    def matches_terms(row: dict[str, Any], terms: list[str]) -> bool:
        for t in terms:
            if has_oracle_or_type(row, t):
                return True
        return False

    def terms_for_tag_owned(tag: str) -> list[str]:
        t = tag.lower()
        if "counter" in t:
            return ['o:"+1/+1 counter"']
        if "token" in t:
            return ['o:"create a token"']
        if "enchant" in t:
            return ["t:enchantment"]
        if "artifact" in t:
            return ["t:artifact"]
        if "draw" in t:
            return ['o:"draw a card"']
        if "ramp" in t or "mana" in t:
            return ['o:"add {"']
        return [t]

    owned_list: list[str] = []
    owned_reasons: dict[str, str] = {}

    def pick_owned(
        predicate, max_count: int, category: str, reason_cb: Any | None = None
    ) -> list[str]:
        picked: list[str] = []
        for n, r in owned.items():
            if n in owned_list:
                continue
            if predicate(r) and row_ci_ok(r):
                if category == "lands" and not land_supports_ci(r):
                    continue
                picked.append(n)
                if reason_cb is not None:
                    try:
                        reason = reason_cb(r)
                        if isinstance(reason, str) and reason:
                            owned_reasons[n] = reason
                    except Exception:
                        pass
            if len(picked) >= max_count:
                break
        owned_list.extend(picked)
        return picked

    # Commander synergy
    commander_tags = suggest_synergy_tags(commander.get("oracle_text"), commander.get("type_line"))

    # Owned categories
    owned_lands = pick_owned(
        lambda r: is_type(r, "Land"), targets["lands"], "lands", reason_cb=lambda r: "Land (CI ok)"
    )
    owned_ramp = pick_owned(
        lambda r: has_tag(r, "Ramp")
        or (is_type(r, "Artifact") and ("mana" in (get_col(r, tags_cols) or "").lower())),
        targets["ramp"],
        "ramp",
        reason_cb=lambda r: "Ramp/Artifact mana",
    )
    owned_draw = pick_owned(
        lambda r: has_tag(r, "Card Draw"), targets["draw"], "draw", reason_cb=lambda r: "Card Draw"
    )
    owned_removal = pick_owned(
        lambda r: (
            has_tag(r, "Artifact/Enchantment Removal")
            or "destroy target" in (get_col(r, tags_cols) or "").lower()
            or "return target" in (get_col(r, tags_cols) or "").lower()
            or "counter target" in (get_col(r, tags_cols) or "").lower()
            or "fight" in (get_col(r, tags_cols) or "").lower()
            or (
                is_type(r, "Instant")
                and any(
                    t in (get_col(r, tags_cols) or "").lower()
                    for t in ["counter", "destroy", "bounce", "return"]
                )
            )
        ),
        targets["removal"],
        "removal",
        reason_cb=lambda r: "Removal",
    )

    owned_synergy: list[str] = []
    for tag in commander_tags:

        def _reason(r, t=tag):
            if has_tag(r, t):
                return f"Synergy tag: {t}"
            for term in terms_for_tag_owned(t):
                if has_oracle_or_type(r, term):
                    return f"Synergy oracle/type: {term}"
            return "Synergy"

        owned_synergy.extend(
            pick_owned(
                lambda r, t=tag: (has_tag(r, t) or matches_terms(r, terms_for_tag_owned(t)))
                and avoids(r),
                max(5, targets["synergy"] // max(1, len(commander_tags))),
                "synergy",
                reason_cb=_reason,
            )
        )

    # If synergy target not met, try more owned picks via oracle/type before external suggestions
    def missing(current: list[str], target: int) -> int:
        return max(0, target - len(current))

    syn_terms_flat: list[str] = []

    def terms_for_tag(tag: str) -> list[str]:
        t = tag.lower()
        if "counter" in t:
            return ['o:"+1/+1 counter"']
        if "token" in t:
            return ['o:"create a token"']
        if "enchant" in t:
            return ["t:enchantment"]
        if "artifact" in t:
            return ["t:artifact"]
        if "draw" in t:
            return ['o:"draw a card"']
        if "ramp" in t or "mana" in t:
            return ['o:"add {"']
        return [t]

    for tag in suggest_synergy_tags(commander.get("oracle_text"), commander.get("type_line")):
        syn_terms_flat.extend(terms_for_tag(tag))
    syn_terms_flat = list(dict.fromkeys(syn_terms_flat))
    if extra_terms:
        for raw in [t.strip() for t in extra_terms.split(",") if t.strip()]:
            syn_terms_flat.extend(terms_for_tag(raw))
    syn_terms_flat = list(dict.fromkeys(syn_terms_flat))

    synergy_needed = missing(owned_synergy, targets["synergy"])
    if prefer_owned_analogs and synergy_needed > 0:

        def pick_owned_by_terms(
            terms: list[str], needed: int, category: str, reason_prefix: str
        ) -> list[str]:
            def _reason(r):
                for term in terms:
                    if has_oracle_or_type(r, term):
                        return f"{reason_prefix}: {term}"
                return reason_prefix

            return pick_owned(
                lambda r: matches_terms(r, terms) and avoids(r), needed, category, reason_cb=_reason
            )

        pick_owned_by_terms(
            syn_terms_flat or ['o:"create a token"', 'o:"+1/+1 counter"'],
            synergy_needed,
            "synergy",
            "Synergy oracle/type",
        )

    deck_owned = sorted(set(owned_lands + owned_ramp + owned_draw + owned_removal + owned_synergy))

    owned_buckets: dict[str, list[str]] = {
        "lands": owned_lands,
        "ramp": owned_ramp,
        "draw": owned_draw,
        "removal": owned_removal,
        "synergy": owned_synergy,
    }

    return {
        "owned": owned,
        "owned_list": deck_owned,
        "owned_reasons": owned_reasons,
        "owned_buckets": owned_buckets,
        "syn_terms_flat": syn_terms_flat,
        "avoid_list": avoid_list,
        "columns": {
            "name_cols": name_cols,
            "types_cols": types_cols,
            "tags_cols": tags_cols,
            "scry_cols": scry_cols,
            "ci_cols": ci_cols,
        },
        "helpers": {
            "get_col": get_col,
            "row_ci_ok": row_ci_ok,
            "land_supports_ci": land_supports_ci,
        },
    }


def build_suggestions(
    ci_str: str,
    budget_per_card: float,
    lands_gu_only: bool,
    avoid_list: list[str],
    targets: dict[str, int],
    owned_buckets: dict[str, list[str]],
    deck_owned: list[str],
    syn_terms_flat: list[str],
) -> list[CardDict]:
    """Propose suggestions for categories honoring CI, budget, and avoid filters."""

    def _price_of(card: CardDict) -> float | None:
        try:
            p = (card.get("prices") or {}).get("usd") or (card.get("prices") or {}).get("usd_foil")
            return float(p) if p is not None else None
        except Exception:
            return None

    def missing(current: list[str], target: int) -> int:
        return max(0, target - len(current))

    def suggest(query_terms: list[str], needed: int, category: str | None = None) -> list[CardDict]:
        if needed <= 0:
            return []
        q = "legal:commander"
        if ci_str:
            q += f" id<={ci_str}"
        group = f"({' OR '.join(query_terms)})" if query_terms else ""
        q += f" usd<={budget_per_card} {group}"
        res = search_scryfall(q, max_results=needed * 2)
        try:
            res = sorted(res, key=lambda c: ((_price_of(c) is None), (_price_of(c) or 9999)))
        except Exception:
            pass
        out: list[CardDict] = []
        seen = set()
        for c in res:
            nm = c.get("name")
            if not nm or nm in seen or nm in deck_owned:
                continue
            if category == "lands" and lands_gu_only:
                tline = (c.get("type_line") or "").lower()
                oracle = (c.get("oracle_text") or "").lower()
                nml = (nm or "").lower()
                if not (
                    "forest" in tline
                    or "island" in tline
                    or "add {g}" in oracle
                    or "add {u}" in oracle
                    or "any color" in oracle
                    or nml
                    in {
                        "command tower",
                        "path of ancestry",
                        "evolving wilds",
                        "terramorphic expanse",
                        "fabled passage",
                        "prismatic vista",
                    }
                ):
                    if (
                        "search your library for" in oracle
                        and ("plains" in oracle or "mountain" in oracle or "swamp" in oracle)
                        and ("forest" not in oracle and "island" not in oracle)
                    ):
                        continue
            if avoid_list:
                blob = ((c.get("type_line") or "") + " " + (c.get("oracle_text") or "")).lower()
                if any(a in blob for a in avoid_list):
                    continue
            seen.add(nm)
            out.append(c)
            if len(out) >= needed:
                break
        return out

    sug_lands = suggest(
        ["t:land"], missing(owned_buckets["lands"], targets["lands"]), category="lands"
    )
    ramp_terms = ['o:"add {"', "t:artifact"]
    sug_ramp = suggest(ramp_terms, missing(owned_buckets["ramp"], targets["ramp"]))
    draw_terms = ['o:"draw a card"', 'o:"draw two cards"']
    sug_draw = suggest(draw_terms, missing(owned_buckets["draw"], targets["draw"]))
    removal_terms = [
        'o:"destroy target artifact"',
        'o:"destroy target enchantment"',
        'o:"return target"',
        'o:"counter target"',
        'o:"fight target"',
        'o:"fight"',
    ]
    sug_removal = suggest(removal_terms, missing(owned_buckets["removal"], targets["removal"]))
    sug_synergy = suggest(
        syn_terms_flat or ['o:"create a token"', 'o:"+1/+1 counter"'],
        missing(owned_buckets["synergy"], targets["synergy"]),
    )

    _seen: set[str] = set()
    deck_suggest: list[CardDict] = []
    for lst in (sug_lands, sug_ramp, sug_draw, sug_removal, sug_synergy):
        for c in lst:
            nm = c.get("name")
            if not nm or nm in _seen or nm in deck_owned:
                continue
            _seen.add(nm)
            deck_suggest.append(c)
    return deck_suggest


def summarize_deck(
    commander_name_out: str,
    ci_str: str,
    total_non_commander: int,
    deck_owned: list[str],
    deck_suggest: list[CardDict],
    owned: dict[str, dict[str, Any]],
    owned_reasons: dict[str, str],
    syn_terms_flat: list[str],
    output: str | None,
    export_moxfield: str | None,
    export_archidekt: str | None,
) -> None:
    """Print summary, preview missed owned candidates, and write outputs."""

    def _price_of(card: CardDict) -> float | None:
        try:
            p = (card.get("prices") or {}).get("usd") or (card.get("prices") or {}).get("usd_foil")
            return float(p) if p is not None else None
        except Exception:
            return None

    typer.echo(
        f"Commander: {commander_name_out} [{ci_str}] — Targets total (excl. commander): {total_non_commander}"
    )
    typer.echo(
        f"Owned selected: {len(deck_owned)} | Suggested: {len(deck_suggest)} | Total: {1 + len(deck_owned) + len(deck_suggest)}"
    )

    def _cat_from_card(card: CardDict) -> str:
        tl = (card.get("type_line") or "").lower()
        oc = (card.get("oracle_text") or "").lower()
        if "land" in tl:
            return "lands"
        if "add {" in oc:
            return "ramp"
        if "draw a card" in oc or "draw two cards" in oc:
            return "draw"
        if any(k in oc for k in ["destroy target", "counter target", "return target", "fight"]):
            return "removal"
        return "synergy"

    def _cat_from_name(name: str) -> str | None:
        c = fetch_scryfall_card(name=name)
        if not c:
            return None
        return _cat_from_card(c)

    owned_summary: dict[str, int] = {"lands": 0, "ramp": 0, "draw": 0, "removal": 0, "synergy": 0}
    for n in deck_owned:
        cat = _cat_from_name(n)
        if cat:
            owned_summary[cat] = owned_summary.get(cat, 0) + 1
    sugg_summary: dict[str, int] = {"lands": 0, "ramp": 0, "draw": 0, "removal": 0, "synergy": 0}
    for s in deck_suggest:
        cat = _cat_from_card(s)
        sugg_summary[cat] = sugg_summary.get(cat, 0) + 1
    typer.echo("\nCategory breakdown (Owned | Suggested):")
    for k in ["lands", "ramp", "draw", "removal", "synergy"]:
        typer.echo(f"- {k.capitalize()}: {owned_summary[k]} | {sugg_summary[k]}")

    # Missed owned previews
    typer.echo("\nMissed owned candidates (top 5):")
    preview_terms = syn_terms_flat or ['o:"create a token"', 'o:"+1/+1 counter"']

    def owns_not_selected() -> list[str]:
        return [n for n in owned.keys() if n not in deck_owned]

    pool = owns_not_selected()
    shown = 0
    for nm in pool:
        if shown >= 5:
            break
        card = fetch_scryfall_card(name=nm)
        if not card:
            continue
        blob = ((card.get("type_line") or "") + " " + (card.get("oracle_text") or "")).lower()
        if any(t.lower().replace('o:"', "").replace('"', "") in blob for t in preview_terms):
            typer.echo(f"- {nm}")
            shown += 1

    # Write outputs
    if output:
        try:
            # Deck CSV with Reason column
            deck_headers = ["Name", "Source", "Category", "Reason"]
            with open(output, "w", encoding="utf-8", newline="") as fw:
                w = csv.writer(fw)
                w.writerow(deck_headers)
                for n in deck_owned:
                    cat = _cat_from_name(n) or "synergy"
                    w.writerow([n, "Owned", cat, owned_reasons.get(n, "")])
                for c in deck_suggest:
                    w.writerow([c.get("name"), "Suggested", _cat_from_card(c), ""])
            typer.echo(f"Wrote CSV: {output}")
        except Exception as e:
            typer.echo(f"Failed to write CSV: {e}")

    if export_moxfield:
        try:
            with open(export_moxfield, "w", encoding="utf-8") as fw:
                fw.write("1 " + commander_name_out + "\n")
                for n in deck_owned:
                    fw.write("1 " + n + "\n")
                for c in deck_suggest:
                    fw.write("1 " + (c.get("name") or "") + "\n")
            typer.echo(f"Wrote Moxfield list: {export_moxfield}")
        except Exception as e:
            typer.echo(f"Failed to write Moxfield: {e}")

    if export_archidekt:
        try:
            with open(export_archidekt, "w", encoding="utf-8", newline="") as fw:
                w = csv.writer(fw)
                w.writerow(["Quantity", "Card Name"])
                w.writerow([1, commander_name_out])
                for n in deck_owned:
                    w.writerow([1, n])
                for c in deck_suggest:
                    w.writerow([1, (c.get("name") or "")])
            typer.echo(f"Wrote Archidekt CSV: {export_archidekt}")
        except Exception as e:
            typer.echo(f"Failed to write Archidekt: {e}")

    return None
