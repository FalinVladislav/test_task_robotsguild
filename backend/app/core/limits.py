from collections import deque
from time import monotonic

from .errors import AnalysisError
from .settings import Settings


class RequestLimits:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.recent: dict[str, deque[float]] = {}
        self.daily: deque[float] = deque()
        self.active = 0

    def acquire(self, client: str):
        now = monotonic()
        while self.daily and self.daily[0] <= now - 86400:
            self.daily.popleft()
        for key in list(self.recent):
            entries = self.recent[key]
            while entries and entries[0] <= now - 60:
                entries.popleft()
            if not entries:
                del self.recent[key]
        entries = self.recent.get(client, deque())
        if len(entries) >= self.settings.rate_per_minute:
            raise AnalysisError(429, "rate_limited", "Слишком много запросов. Попробуйте чуть позже.", max(1, int(entries[0] + 60 - now) + 1))
        if len(self.daily) >= self.settings.daily_limit or self.active >= self.settings.concurrent_limit:
            raise AnalysisError(503, "unavailable", "Сервис сейчас занят. Попробуйте позже.")
        entries.append(now)
        self.recent[client] = entries
        self.daily.append(now)
        self.active += 1

    def release(self):
        self.active -= 1
