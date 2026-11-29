import asyncio
from collections.abc import Iterator
from contextlib import contextmanager

from quakeradar.domain.quake import Quake

QUEUE_SIZE = 100
MAX_SUBSCRIBERS = 200


class QuakeBroadcaster:
    """Publicador em memória, com uma fila por navegador conectado."""

    def __init__(self, max_subscribers: int = MAX_SUBSCRIBERS) -> None:
        self._queues: set[asyncio.Queue[Quake]] = set()
        self._max_subscribers = max_subscribers

    @property
    def full(self) -> bool:
        return len(self._queues) >= self._max_subscribers

    @contextmanager
    def subscribe(self) -> Iterator[asyncio.Queue[Quake]]:
        queue: asyncio.Queue[Quake] = asyncio.Queue(QUEUE_SIZE)
        self._queues.add(queue)
        try:
            yield queue
        finally:
            self._queues.discard(queue)

    def publish(self, quake: Quake) -> None:
        for queue in self._queues:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(quake)
