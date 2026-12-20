"""Thread-safe in-memory request metrics exposed at GET /metrics."""
import math
import threading
from collections import deque


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile; 0.0 for an empty list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


class Metrics:
    def __init__(self, window: int = 1000):
        self._lock = threading.Lock()
        self.requests = 0
        self.errors = 0  # responses with status >= 500
        self.latencies_ms: deque[float] = deque(maxlen=window)

    def record(self, latency_ms: float, status: int) -> None:
        with self._lock:
            self.requests += 1
            self.errors += status >= 500
            self.latencies_ms.append(latency_ms)

    def snapshot(self) -> dict:
        with self._lock:
            lat = list(self.latencies_ms)
            return {
                "requests_total": self.requests,
                "errors_total": self.errors,
                "error_rate": round(self.errors / self.requests, 4) if self.requests else 0.0,
                "avg_latency_ms": round(sum(lat) / len(lat), 2) if lat else 0.0,
                "p95_latency_ms": round(percentile(lat, 95), 2),
            }


metrics = Metrics()
