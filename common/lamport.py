import threading


class LamportClock:
    def __init__(self, initial: int = 0) -> None:
        self._time = initial
        self._lock = threading.Lock()

    def tick(self) -> int:
        with self._lock:
            self._time += 1
            return self._time

    def update(self, remote_time: int) -> int:
        with self._lock:
            self._time = max(self._time, remote_time) + 1
            return self._time

    @property
    def now(self) -> int:
        with self._lock:
            return self._time
