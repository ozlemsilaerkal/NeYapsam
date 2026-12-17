"""Basit, bellek içi deneme sınırlayıcı (kaba kuvvet şifre denemelerine karşı).

Not: Bellekte tuttuğu için sunucu yeniden başlayınca sıfırlanır ve birden fazla sunucu
kopyası arasında paylaşılmaz. Tek sunuculu bir MVP için yeterli; büyürse Redis gibi
ortak bir depoya taşınmalı.
"""

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, max_attempts: int, window_seconds: int):
        self.max_attempts = max_attempts
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and now - hits[0] > self.window:
            hits.popleft()
        return hits

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.monotonic())) >= self.max_attempts

    def hit(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._prune(key, now).append(now)

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


# Aynı e-posta + IP için 15 dakikada 5 hatalı giriş
login_limiter = RateLimiter(max_attempts=5, window_seconds=15 * 60)
# Aynı IP'den saatte 10 kayıt
register_limiter = RateLimiter(max_attempts=10, window_seconds=60 * 60)
