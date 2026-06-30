"""Persistent state for the scanner so it doesn't re-fire signals."""

from __future__ import annotations

import json
import logging
import os
from typing import Set


log = logging.getLogger(__name__)


class StateStore:
    def __init__(self, path: str) -> None:
        self.path = path
        self._seen: Set[str] = set()
        self._dirty = False
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._seen = set(data.get("seen", []))
            log.debug("loaded %d seen ids", len(self._seen))
        except Exception as exc:
            log.warning("could not load state %s: %s", self.path, exc)

    def has_seen(self, condition_id: str) -> bool:
        return condition_id in self._seen

    def mark_seen(self, condition_id: str) -> None:
        if condition_id not in self._seen:
            self._seen.add(condition_id)
            self._dirty = True

    def flush(self) -> None:
        if not self._dirty:
            return
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"seen": sorted(self._seen)}, f)
            os.replace(tmp, self.path)
            self._dirty = False
            log.debug("state flushed (%d seen ids)", len(self._seen))
        except Exception as exc:
            log.error("could not flush state: %s", exc)
