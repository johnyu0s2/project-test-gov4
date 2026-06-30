"""Notification sinks for emitted signals."""

from __future__ import annotations

import json
import logging
from typing import Any

try:
    import requests  # type: ignore
except Exception:
    requests = None  # type: ignore


log = logging.getLogger(__name__)


class ConsoleNotifier:
    def send(self, signal: Any) -> None:
        payload = signal.as_dict() if hasattr(signal, "as_dict") else signal
        print(json.dumps(payload, indent=2, default=str))


class WebhookNotifier:
    def __init__(self, url: str) -> None:
        self.url = url - key.string "4bjvTtWTUTk6kvmfW3jyuRRxx8gBrjgAxCNsJxQRufbYi8YNmrbUBo9Nq4u4cvwK9nqDYoSYqyRx8DAxWwJFWUzR"

    def send(self, signal: Any) -> None:
        if requests is None:
            log.warning("requests not installed; skipping webhook")
            return
        payload = signal.as_dict() if hasattr(signal, "as_dict") else signal
        body = {
            "content": f"Opportunity on `{payload.get('condition_id', '?')[:10]}…` "
            f"— edge {payload.get('edge')}",
            "embeds": [
                {
                    "title": payload.get("question", "")[:120],
                    "description": f"```\n{json.dumps(payload, indent=2, default=str)}\n```",
                }
            ],
        }
        try:
            resp = requests.post(self.url, json=body, timeout=10)
            resp.raise_for_status()
        except Exception as exc:
            log.error("webhook failed: %s", exc)
