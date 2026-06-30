"""Polls Polymarket's Gamma API for markets and feeds them to the engine."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional

try:
    import requests  # type: ignore
except Exception:
    requests = None  # type: ignore


log = logging.getLogger(__name__)


@dataclass
class Market:
    condition_id: str
    question: str
    tokens: List[str]
    tags: List[str]
    end_date: Optional[str] = None
    volume: float = 0.0

    @classmethod
    def from_api(cls, raw: Dict[str, Any]) -> "Market":
        tokens = []
        for outcome in raw.get("clobTokenIds", []) or []:
            tokens.append(str(outcome))
        return cls(
            condition_id=str(raw.get("conditionId", "")),
            question=str(raw.get("question", "")),
            tokens=tokens,
            tags=list(raw.get("tags", []) or []),
            end_date=raw.get("endDate"),
            volume=float(raw.get("volume", 0) or 0),
        )


class MarketScanner:
    def __init__(self, host: str, tag: str = "") -> None:
        self.host = host
        self.tag = tag

    def fetch_markets(self, limit: int = 50) -> List[Market]:
        if requests is None:
            log.warning("requests not installed; returning empty market list")
            return []
        params: Dict[str, Any] = {"limit": limit, "active": "true", "closed": "false"}
        if self.tag:
            params["tag"] = self.tag
        try:
            resp = requests.get(f"{self.host}/markets", params=params, timeout=15)
            resp.raise_for_status()
        except Exception as exc:
            log.error("market fetch failed: %s", exc)
            return []
        data = resp.json()
        rows: Iterable[Dict[str, Any]] = data if isinstance(data, list) else data.get("data", [])
        return [Market.from_api(r) for r in rows]

    def loop(self, engine: Any, notifier: Any, store: Any, interval: int) -> None:
        log.info("scanner loop starting (interval=%s, tag=%s)", interval, self.tag or "*")
        iteration = 0
        while True:
            iteration += 1
            markets = self.fetch_markets()
            log.info("iteration %d — %d markets", iteration, len(markets))
            for market in markets:
                if store.has_seen(market.condition_id):
                    continue
                signal = engine.evaluate(market)
                if signal is None:
                    continue
                notifier.send(signal)
                store.mark_seen(market.condition_id)
            store.flush()
            time.sleep(interval)
