"""Persistent JSON cache for the last successful, non-empty BNM RateSet."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from currency_converter.models import CurrencyRate, RateSet

CACHE_SCHEMA_VERSION = 1


class RateCache:
    """Stores and loads the last successful non-empty RateSet as JSON."""

    def __init__(self, cache_path: Path | str) -> None:
        self.path = Path(cache_path)

    def save(self, rate_set: RateSet) -> None:
        """Persist a non-empty RateSet to disk atomically."""
        if not isinstance(rate_set, RateSet) or not rate_set.rates:
            raise ValueError("Only a non-empty RateSet can be cached.")

        payload: dict[str, Any] = {
            "schema_version": CACHE_SCHEMA_VERSION,
            "requested_date": rate_set.requested_date.isoformat(),
            "lookup_date": rate_set.lookup_date.isoformat(),
            "effective_date": rate_set.effective_date.isoformat(),
            "source": rate_set.source,
            "source_url": rate_set.source_url,
            "rates": [
                {
                    "code": rate.code,
                    "name": rate.name,
                    "numeric_code": rate.numeric_code,
                    "nominal": rate.nominal,
                    "value_mdl": str(rate.value_mdl),
                }
                for rate in sorted(rate_set.rates.values(), key=lambda r: r.code)
            ],
        }

        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=f".{self.path.name}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(tmp_name, self.path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def load(self) -> RateSet | None:
        """Load the cached RateSet with origin='cache', or return None if missing/invalid."""
        if not self.path.exists():
            return None

        try:
            raw_text = self.path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None

        if not isinstance(payload, dict):
            return None
        if payload.get("schema_version") != CACHE_SCHEMA_VERSION:
            return None

        try:
            requested_date = date.fromisoformat(str(payload["requested_date"]))
            lookup_date = date.fromisoformat(str(payload["lookup_date"]))
            effective_date = date.fromisoformat(str(payload["effective_date"]))
            source = str(payload["source"])
            source_url = str(payload["source_url"])
            raw_rates = payload["rates"]
            if not isinstance(raw_rates, list) or not raw_rates:
                return None

            rates: dict[str, CurrencyRate] = {}
            for item in raw_rates:
                if not isinstance(item, dict):
                    return None
                code = str(item["code"]).strip().upper()
                name = str(item["name"])
                numeric_code = item.get("numeric_code")
                if numeric_code is not None:
                    numeric_code = str(numeric_code)
                nominal = int(item["nominal"])
                value_mdl = Decimal(str(item["value_mdl"]))
                rates[code] = CurrencyRate(
                    code=code,
                    name=name,
                    numeric_code=numeric_code,
                    nominal=nominal,
                    value_mdl=value_mdl,
                )

            return RateSet(
                requested_date=requested_date,
                lookup_date=lookup_date,
                effective_date=effective_date,
                source=source,
                source_url=source_url,
                rates=rates,
                origin="cache",
            )
        except (KeyError, TypeError, ValueError, InvalidOperation):
            return None
