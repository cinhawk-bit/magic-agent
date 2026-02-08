"""Airtable hygiene utilities and client.

- Never log API keys or tokens; redact sensitive values when formatting.
- Validate payload fields against allowed schema before network calls.
- Apply lightweight rate limiting and exponential backoff on 429/5xx.

Designed to be dependency-light. Uses Python stdlib + urllib.
"""

from __future__ import annotations

import json
import time
import random
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional, Tuple
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

try:
    # Prefer src core config when available
    from ..core.config import get as cfg_get, load as cfg_load
    try:
        cfg_load(required_keys=[])
    except Exception:
        pass
except Exception:
    def cfg_get(key: str, default: Optional[str] = None) -> Optional[str]:
        import os
        return os.environ.get(key, default)


# --------- Sanitization helpers ---------

REDACT_KEYS = {"api_key", "token", "authorization", "Authorization", "bearer"}


def mask_token(value: Optional[str], head: int = 4, tail: int = 4) -> str:
    if not value:
        return "<redacted>"
    s = str(value)
    if len(s) <= (head + tail):
        return "<redacted>"
    return f"{s[:head]}…{s[-tail:]}"


def redact_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in d.items():
        if str(k).lower() in REDACT_KEYS:
            out[k] = mask_token(str(v))
        else:
            out[k] = v
    return out


def sanitize_record_fields(fields: Dict[str, Any], max_len: int = 10000) -> Dict[str, Any]:
    """Normalize string values, strip whitespace, drop empties, cap length."""
    out: Dict[str, Any] = {}
    for k, v in fields.items():
        if v is None:
            continue
        if isinstance(v, str):
            s = v.strip()
            if not s:
                continue
            if len(s) > max_len:
                s = s[:max_len]
            out[k] = s
        else:
            out[k] = v
    return out


# --------- Validation helpers ---------


def validate_fields(fields: Dict[str, Any], allowed: Iterable[str], strict: bool = True) -> Tuple[bool, set[str], set[str]]:
    allowed_set = set(str(a) for a in allowed)
    keys = set(fields.keys())
    missing = allowed_set - keys if strict else set()
    extra = keys - allowed_set
    ok = (not missing) and (not extra if strict else True)
    return ok, missing, extra


# --------- Rate-limit + Backoff client ---------

@dataclass
class BackoffConfig:
    retries: int = 5
    initial_delay: float = 0.5
    max_delay: float = 8.0
    jitter: float = 0.25


@dataclass
class RateLimitConfig:
    min_interval: float = 0.2  # seconds between requests


class AirtableClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.airtable.com/v0",
        backoff: Optional[BackoffConfig] = None,
        rate_limit: Optional[RateLimitConfig] = None,
    ) -> None:
        self.api_key = api_key or cfg_get("AIRTABLE_API_KEY") or ""
        self.base_url = base_url.rstrip("/")
        self.backoff = backoff or BackoffConfig()
        self.rate_limit = rate_limit or RateLimitConfig()
        self._last_request_time: float = 0.0

    # ---- Internal helpers ----

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _sleep_for_rate_limit(self) -> None:
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self.rate_limit.min_interval:
            time.sleep(self.rate_limit.min_interval - elapsed)
        self._last_request_time = time.time()

    def _should_retry(self, status: int) -> bool:
        if status == 429:
            return True
        if status >= 500:
            return True
        return False

    def _retry_delay(self, attempt: int) -> float:
        delay = min(self.backoff.max_delay, self.backoff.initial_delay * (2 ** attempt))
        # Add jitter
        delay *= 1 + (random.random() - 0.5) * 2 * self.backoff.jitter
        return max(0.0, delay)

    # ---- Public API ----

    def url(self, base_id: str, table_name: str) -> str:
        # Percent-encode table names to support spaces/special characters
        table_enc = quote(table_name, safe="")
        return f"{self.base_url}/{base_id}/{table_enc}"

    def list_records(
        self,
        base_id: str,
        table_name: str,
        page_size: int = 100,
        fields: Optional[Iterable[str]] = None,
        filter_formula: Optional[str] = None,
    ) -> Dict[str, Any]:
        params = {"pageSize": page_size}
        if fields:
            params["fields[]"] = list(fields)
        if filter_formula:
            params["filterByFormula"] = filter_formula
        return self._request("GET", self.url(base_id, table_name), params=params)

    def create_records(
        self,
        base_id: str,
        table_name: str,
        records: Iterable[Dict[str, Any]],
        typecast: bool = False,
    ) -> Dict[str, Any]:
        payload = {
            "records": [{"fields": sanitize_record_fields(r)} for r in records],
            "typecast": bool(typecast),
        }
        return self._request("POST", self.url(base_id, table_name), json_data=payload)

    def update_records(
        self,
        base_id: str,
        table_name: str,
        updates: Iterable[Tuple[str, Dict[str, Any]]],
        typecast: bool = False,
    ) -> Dict[str, Any]:
        payload = {
            "records": [
                {"id": rec_id, "fields": sanitize_record_fields(fields)} for rec_id, fields in updates
            ],
            "typecast": bool(typecast),
        }
        return self._request("PATCH", self.url(base_id, table_name), json_data=payload)

    def delete_records(
        self,
        base_id: str,
        table_name: str,
        record_ids: Iterable[str],
    ) -> Dict[str, Any]:
        # DELETE supports multiple via query params: records[]=rec1&records[]=rec2
        params = {"records[]": list(record_ids)}
        return self._request("DELETE", self.url(base_id, table_name), params=params)

    # ---- Core request with backoff ----

    def _request(
        self,
        method: str,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self._sleep_for_rate_limit()
        query = f"?{urlencode(params, doseq=True)}" if params else ""
        full_url = f"{url}{query}"
        body: Optional[bytes] = None
        if json_data is not None:
            # Redact sensitive keys from any logging formats, but do not log here.
            body = json.dumps(json_data).encode("utf-8")
        headers = self._headers()

        attempt = 0
        while True:
            req = Request(full_url, data=body, headers=headers, method=method)
            try:
                with urlopen(req, timeout=30) as resp:
                    data = resp.read()
                    try:
                        return json.loads(data.decode("utf-8"))
                    except Exception:
                        return {"raw": data}
            except HTTPError as e:
                status = e.code
                # Never include Authorization/keys in error surfaces
                err_info = {
                    "status": status,
                    "reason": getattr(e, "reason", ""),
                    "url": full_url,
                }
                if not self._should_retry(status) or attempt >= self.backoff.retries:
                    raise RuntimeError(f"Airtable request failed: {err_info}")
                delay = self._retry_delay(attempt)
                time.sleep(delay)
                attempt += 1
                continue
            except URLError as e:
                # Network error; backoff
                if attempt >= self.backoff.retries:
                    raise RuntimeError(f"Airtable network error after retries: {str(e)}")
                delay = self._retry_delay(attempt)
                time.sleep(delay)
                attempt += 1
                continue


__all__ = [
    "AirtableClient",
    "BackoffConfig",
    "RateLimitConfig",
    "mask_token",
    "redact_dict",
    "sanitize_record_fields",
    "validate_fields",
    "quote",
]
