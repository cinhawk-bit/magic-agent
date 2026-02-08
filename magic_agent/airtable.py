from __future__ import annotations

import os
from collections.abc import Iterable
from typing import Any, TypedDict

import requests


class AirtableBase(TypedDict):
    id: str
    name: str


class AirtableTable(TypedDict):
    id: str
    name: str


def get_airtable_api_key() -> str | None:
    key = os.environ.get("AIRTABLE_API_KEY")
    return key


def fetch_airtable_records(
    base_id: str,
    table_name: str,
    *,
    view: str | None = None,
    fields: Iterable[str] | None = None,
    page_size: int = 100,
) -> list[dict[str, Any]]:
    """Fetch records from Airtable REST API v0 and return a list of field dicts.

    Requires env `AIRTABLE_API_KEY`. Supports optional view and field selection.
    """
    api_key = get_airtable_api_key()
    if not api_key:
        raise RuntimeError("AIRTABLE_API_KEY missing; set it in your vault or .env")
    url = f"https://api.airtable.com/v0/{base_id}/{table_name}"
    headers = {"Authorization": f"Bearer {api_key}"}
    params: dict[str, object] = {"pageSize": page_size}
    if view:
        params["view"] = view
    if fields:
        # `fields[]` can be repeated; requests supports list values
        params["fields[]"] = list(fields)

    out: list[dict[str, Any]] = []
    offset: str | None = None
    while True:
        if offset:
            params["offset"] = offset
        resp = requests.get(url, headers=headers, params=params, timeout=20)
        if resp.status_code != 200:
            raise RuntimeError(f"Airtable HTTP {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        for rec in data.get("records", []):
            fields_dict = rec.get("fields", {}) or {}
            # Preserve record id for traceability
            fields_dict["_airtable_id"] = rec.get("id")
            out.append(fields_dict)
        offset = data.get("offset")
        if not offset:
            break
    return out


def write_csv(
    records: list[dict[str, Any]], output_path: str, *, preferred_order: list[str] | None = None
) -> int:
    """Write Airtable records to CSV, inferring headers from union of fields.

    If `preferred_order` is given, those columns are ordered first when present.
    """
    if not records:
        # still write an empty file with no rows and no headers
        with open(output_path, "w", encoding="utf-8", newline="") as fw:
            fw.write("")
        return 0
    # Union of keys
    keys: list[str] = []
    seen = set()
    # respect preferred order first
    for k in preferred_order or []:
        if any(k in r for r in records) and k not in seen:
            keys.append(k)
            seen.add(k)
    # add remaining
    for r in records:
        for k in r.keys():
            if k not in seen:
                keys.append(k)
                seen.add(k)

    import csv

    with open(output_path, "w", encoding="utf-8", newline="") as fw:
        writer = csv.DictWriter(fw, fieldnames=keys)
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k) for k in keys})
    return len(records)


def list_bases() -> list[AirtableBase]:
    """Return list of accessible bases: [{id, name}], using AIRTABLE_API_KEY."""
    api_key = get_airtable_api_key()
    if not api_key:
        raise RuntimeError("AIRTABLE_API_KEY missing; set it in your vault or .env")
    url = "https://api.airtable.com/v0/meta/bases"
    headers = {"Authorization": f"Bearer {api_key}"}
    resp = requests.get(url, headers=headers, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"Airtable HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    out: list[AirtableBase] = []
    for b in data.get("bases", []) or []:
        out.append({"id": b.get("id"), "name": b.get("name")})
    return out


def list_tables(base_id: str) -> list[AirtableTable]:
    """Return list of tables in a base: [{id, name}], using AIRTABLE_API_KEY."""
    api_key = get_airtable_api_key()
    if not api_key:
        raise RuntimeError("AIRTABLE_API_KEY missing; set it in your vault or .env")
    url = f"https://api.airtable.com/v0/meta/bases/{base_id}/tables"
    headers = {"Authorization": f"Bearer {api_key}"}
    resp = requests.get(url, headers=headers, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"Airtable HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    out: list[AirtableTable] = []
    for t in data.get("tables", []) or []:
        out.append({"id": t.get("id"), "name": t.get("name")})
    return out
