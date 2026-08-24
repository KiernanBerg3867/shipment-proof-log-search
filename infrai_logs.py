"""Small Infrai logs boundary used by the shipment service."""

from __future__ import annotations

import os
import time
from typing import Any

import requests


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: dict[str, Any], status_code: int) -> None:
        super().__init__(detail.get("message", code))
        self.code = code
        self.detail = detail
        self.status_code = status_code


class InfraiLogs:
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = "https://api.infrai.cc"

    def ingest(self, entries: list[dict[str, Any]], idempotency_key: str) -> dict[str, Any]:
        return self._call(
            "POST",
            "/v1/logs/ingest",
            json={"entries": entries, "idempotency_key": idempotency_key},
        )

    def search(self, query: str, *, service: str, trace_id: str | None = None) -> dict[str, Any]:
        params = {"q": query, "service": service}
        if trace_id:
            params["trace_id"] = trace_id
        return self._call("GET", "/v1/logs/search", params=params)

    def _call(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        for attempt in range(4):
            response = requests.request(
                method=method,
                url=f"{self.base_url}{path}",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=json,
                params=params,
                timeout=20,
            )
            envelope = response.json()

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 0.25 * (2**attempt)
                time.sleep(delay)
                continue
            if response.status_code >= 500:
                response.raise_for_status()
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
            return envelope.get("data") or {}

        raise RuntimeError("Infrai log request exhausted its retry budget")
