"""Bounded, process-local rate and duplicate tracking for the connection spike."""

from time import monotonic

from fastapi import HTTPException


class Admission:
    def __init__(self) -> None:
        self.windows: dict[str, tuple[float, int]] = {}
        self.messages: dict[str, float] = {}
        self.active = 0

    def enter(self, sender: str, message_key: str) -> bool:
        now = monotonic()
        self.windows = {k: v for k, v in self.windows.items() if v[0] > now}
        self.messages = {k: v for k, v in self.messages.items() if v > now}
        if message_key in self.messages:
            return False
        if self.active >= 4 or len(self.messages) >= 1024:
            raise HTTPException(429, "agent_busy", headers={"Retry-After": "60"})
        if sender not in self.windows and len(self.windows) >= 1024:
            raise HTTPException(429, "agent_busy", headers={"Retry-After": "60"})
        for key, limit in (("global", 60), (sender, 10)):
            _, count = self.windows.get(key, (now + 60, 0))
            if count >= limit:
                raise HTTPException(429, "rate_limited", headers={"Retry-After": "60"})
        for key in ("global", sender):
            deadline, count = self.windows.get(key, (now + 60, 0))
            self.windows[key] = (deadline, count + 1)
        self.messages[message_key] = now + 300
        self.active += 1
        return True

    def leave(self, message_key: str, success: bool) -> None:
        self.active -= 1
        if not success:
            self.messages.pop(message_key, None)
