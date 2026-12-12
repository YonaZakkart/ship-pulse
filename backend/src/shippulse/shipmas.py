"""Optional, bounded Merry Shipmas user counting with HMAC-only identifiers."""

import asyncio
import hmac
from collections import OrderedDict

import httpx

PROJECT_ID = "shippulse-ac1683"
INGEST_URL = "https://app.merryshipmas.com/api/v1/public/users"


class ShipmasTracker:
    def __init__(self, key: str, client: httpx.AsyncClient) -> None:
        self._key = key.strip()
        self._client = client
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=128)
        self._pending: set[str] = set()
        self._seen: OrderedDict[str, None] = OrderedDict()

    @property
    def enabled(self) -> bool:
        return bool(self._key)

    def record(self, sender: str) -> None:
        """Queue a pseudonymous identifier without doing network I/O on the chat path."""
        raw = sender.strip()
        if not self.enabled or not raw:
            return
        digest = hmac.digest(
            self._key.encode("utf-8"),
            f"{PROJECT_ID}:fetch:{raw}".encode(),
            "sha256",
        ).hex()
        person = f"u_{digest[:24]}"
        if person in self._pending or person in self._seen:
            return
        try:
            self.queue.put_nowait(person)
        except asyncio.QueueFull:
            return
        self._pending.add(person)

    async def run(self) -> None:
        """Deliver at most one event at a time; failures never fail a conversation."""
        while True:
            person = await self.queue.get()
            try:
                async with asyncio.timeout(3):
                    async with self._client.stream(
                        "POST",
                        INGEST_URL,
                        json={
                            "project_id": PROJECT_ID,
                            "channel": "fetch",
                            "hashed_person_id": person,
                        },
                        headers={"X-MS-Ingest-Key": self._key},
                        follow_redirects=False,
                    ) as response:
                        response.raise_for_status()
                self._seen[person] = None
                if len(self._seen) > 1024:
                    self._seen.popitem(last=False)
            except (httpx.HTTPError, TimeoutError, ValueError):
                # No immediate retries, plaintext identifiers, credentials, or response logs.
                pass
            finally:
                self._pending.discard(person)
                self.queue.task_done()
