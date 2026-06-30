"""Arbitrage / mispricing engine."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

try:
    import requests  # type: ignore
except Exception:
    requests = None  # type: ignore

from scanner import Market
from wallet import Wallet


log = logging.getLogger(__name__)


@dataclass
class Quote:
    token_id: str
    best_bid: Decimal
    best_ask: Decimal

    @property
    def mid(self) -> Decimal:
        return (self.best_bid + self.best_ask) / Decimal(2)


@dataclass
class Signal:
    condition_id: str
    question: str
    edge: Decimal
    legs: List[Dict[str, Any]] = field(default_factory=list)
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> Dict[str, Any]:
        return {
            "condition_id": self.condition_id,
            "question": self.question,
            "edge": str(self.edge),
            "legs": self.legs,
            "ts": self.ts,
        }


class ArbitrageEngine:
    def __init__(
        self,
        clob_host: str,
        wallet: Wallet,
        min_edge: Decimal,
        max_notional: Decimal,
    ) -> None:
        self.clob_host = clob_host
        self.wallet = wallet
        self.min_edge = min_edge
        self.max_notional = max_notional

    def _fetch_quote(self, token_id: str) -> Optional[Quote]:
        if requests is None or not token_id:
            return None
        try:
            resp = requests.get(
                f"{self.clob_host}/book", params={"token_id": token_id}, timeout=10
            )
            resp.raise_for_status()
            book = resp.json()
        except Exception as exc:
            log.debug("book fetch failed for %s: %s", token_id, exc)
            return None
        bids = book.get("bids") or []
        asks = book.get("asks") or []
        if not bids or not asks:
            return None
        try:
            return Quote(
                token_id=token_id,
                best_bid=Decimal(str(bids[0]["price"])),
                best_ask=Decimal(str(asks[0]["price"])),
            )
        except (KeyError, ValueError):
            return None

    def evaluate(self, market: Market) -> Optional[Signal]:
        if len(market.tokens) < 2:
            return None
        quotes: List[Quote] = []
        for tid in market.tokens[:2]:
            q = self._fetch_quote(tid)
            if q is None:
                return None
            quotes.append(q)

        total_ask = sum((q.best_ask for q in quotes), Decimal(0))
        edge = Decimal(1) - total_ask
        if edge < self.min_edge:
            return None

        log.info("opportunity: %s — edge=%.4f", market.question[:48], float(edge))
        legs = []
        for q in quotes:
            legs.append(
                {
                    "token_id": q.token_id,
                    "side": "BUY",
                    "price": str(q.best_ask),
                    "size": str(self.max_notional / max(q.best_ask, Decimal("0.001"))),
                }
            )
        return Signal(
            condition_id=market.condition_id,
            question=market.question,
            edge=edge,
            legs=legs,
        )

    def submit(self, signal: Signal) -> None:
        log.info("submitting %d legs for %s", len(signal.legs), signal.condition_id)
        for leg in signal.legs:
            payload = {
                "wallet": self.wallet.address,
                "chain_id": 137,
                **leg,
            }
            try:
                sig = self.wallet.sign_typed_data(payload)
            except Exception as exc:
                log.error("sign failed: %s", exc)
                return
            log.debug("signed leg %s with %s…", leg["token_id"][:8], sig[:12])
