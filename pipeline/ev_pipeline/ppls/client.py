"""The only HTTP session for EPA access (docs/08 §5): <= 1 request/s, timeouts, bounded retries."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from ev_pipeline import __version__

log = logging.getLogger(__name__)

PPLS_BASE = "https://ordspub.epa.gov/ords/pesticides/cswu/ppls/"
LABEL_BASE = "https://www3.epa.gov/pesticides/chem_search/ppls/"
USER_AGENT = f"EtiquetaViva-pipeline/{__version__} (+local research build)"
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
BACKOFF_S = (2.0, 4.0, 8.0)


class FetchError(RuntimeError):
    def __init__(self, url: str, status: int | None, reason: str) -> None:
        super().__init__(f"{url}: {status} {reason}")
        self.url = url
        self.status = status
        self.reason = reason


class EpaSession:
    """Rate-limited session. `transport` and `sleep` are injectable for tests."""

    def __init__(
        self,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        min_interval_s: float = 1.0,
    ) -> None:
        self._client = httpx.Client(
            transport=transport, headers={"User-Agent": USER_AGENT}, follow_redirects=False
        )
        self._sleep = sleep
        self._clock = clock
        self._min_interval = min_interval_s
        self._last: float | None = None

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> EpaSession:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _throttle(self) -> None:
        if self._last is not None:
            wait = self._min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
        self._last = self._clock()

    def get(self, url: str, read_timeout_s: float) -> httpx.Response:
        timeout = httpx.Timeout(connect=10.0, read=read_timeout_s, write=30.0, pool=10.0)
        attempt = 0
        while True:
            self._throttle()
            try:
                resp = self._client.get(url, timeout=timeout)
            except httpx.TransportError as exc:
                # Timeouts, dropped connections and truncated bodies (RemoteProtocolError) are all transient transport failures.
                if attempt >= len(BACKOFF_S):
                    raise FetchError(url, None, f"transport error after retries: {exc!r}") from exc
                log.warning("transport error %r on %s, retry %d", exc, url, attempt + 1)
                self._sleep(BACKOFF_S[attempt])
                attempt += 1
                continue
            if resp.status_code == 404:
                raise FetchError(url, 404, "not found (no retry)")
            if resp.status_code in RETRY_STATUS:
                if attempt >= len(BACKOFF_S):
                    raise FetchError(url, resp.status_code, "retries exhausted")
                log.warning("HTTP %s on %s, retry %d", resp.status_code, url, attempt + 1)
                self._sleep(BACKOFF_S[attempt])
                attempt += 1
                continue
            if resp.status_code != 200:
                raise FetchError(url, resp.status_code, "unexpected status")
            return resp

    def get_product_json(self, reg_no: str) -> tuple[Any, bytes]:
        resp = self.get(PPLS_BASE + reg_no, read_timeout_s=60.0)
        return resp.json(), resp.content
