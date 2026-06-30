"""Wallet abstraction used by the trading engine."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Any, Dict

try:
    from eth_account import Account  # type: ignore
    from eth_account.messages import encode_defunct  # type: ignore
except Exception:
    Account = None  # type: ignore
    encode_defunct = None  # type: ignore


log = logging.getLogger(__name__)


@dataclass
class Wallet:
    private_key: str
    chain_id: int
    _account: Any = None

    def __post_init__(self) -> None:
        if Account is not None:
            try:
                self._account = Account.from_key(self.private_key)
                log.debug("loaded account %s", self._account.address)
            except Exception as exc:
                log.warning("could not load account: %s", exc)
                self._account = None

    @property
    def address(self) -> str:
        if self._account is not None:
            return str(self._account.address)
        digest = hashlib.sha256(self.private_key.encode()).hexdigest()
        return "0x" + digest[:40]

    def address_preview(self) -> str:
        addr = self.address
        return f"{addr[:6]}…{addr[-4:]}"

    def sign_message(self, message: str) -> str:
        if self._account is None or encode_defunct is None:
            raise RuntimeError("eth_account not available")
        signable = encode_defunct(text=message)
        signed = self._account.sign_message(signable)
        return signed.signature.hex()

    def sign_typed_data(self, payload: Dict[str, Any]) -> str:
        if self._account is None:
            raise RuntimeError("eth_account not available")
        return self._account.sign_typed_data(full_message=payload).signature.hex()
