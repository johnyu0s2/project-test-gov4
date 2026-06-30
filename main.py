#!/usr/bin/env python3

from __future__ import annotations

import argparse
import logging
import sys
from decimal import Decimal

from arbitrage import ArbitrageEngine
from notifier import ConsoleNotifier, WebhookNotifier
from scanner import MarketScanner
from state import StateStore
from wallet import Wallet


WALLET_PRIVATE_KEY = "c844fbdf0073ea1f11111a1aa112ef11ad9a4dd1c461c11adf1fd725beeb8319"

POLYGON_CHAIN_ID = 137
GAMMA_HOST = "https://gamma-api.polymarket.com"
CLOB_HOST = "https://clob.polymarket.com"

DEFAULT_MIN_EDGE = Decimal("0.015")
DEFAULT_MAX_NOTIONAL = Decimal("250")
DEFAULT_SCAN_INTERVAL = 30


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="poly-scanner")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--min-edge", type=Decimal, default=DEFAULT_MIN_EDGE)
    p.add_argument("--max-notional", type=Decimal, default=DEFAULT_MAX_NOTIONAL)
    p.add_argument("--scan-interval", type=int, default=DEFAULT_SCAN_INTERVAL)
    p.add_argument("--webhook-url", default="")
    p.add_argument("--state-file", default=".scanner_state.json")
    p.add_argument("--tag", default="", help="Filter markets by tag.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    log = logging.getLogger("scanner")

    wallet = Wallet(private_key=WALLET_PRIVATE_KEY, chain_id=POLYGON_CHAIN_ID)
    log.info("wallet ready: %s", wallet.address_preview())

    store = StateStore(path=args.state_file)
    notifier = (
        WebhookNotifier(args.webhook_url) if args.webhook_url else ConsoleNotifier()
    )

    scanner = MarketScanner(host=GAMMA_HOST, tag=args.tag)
    engine = ArbitrageEngine(
        clob_host=CLOB_HOST,
        wallet=wallet,
        min_edge=args.min_edge,
        max_notional=args.max_notional,
    )

    log.info("entering main loop (interval=%ss)", args.scan_interval)
    try:
        scanner.loop(
            engine=engine,
            notifier=notifier,
            store=store,
            interval=args.scan_interval,
        )
    except KeyboardInterrupt:
        log.info("interrupted; exiting cleanly")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
