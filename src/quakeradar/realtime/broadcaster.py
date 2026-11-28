import asyncio
from collections.abc import Iterator
from contextlib import contextmanager

from quakeradar.domain.quake import Quake

QUEUE_SIZE = 100


class QuakeBroadcaster:
    """Publicador em memória, com uma fila por navegador conectado."""

    def __init__(self) -> None:
        self._queues: set[asyncio.Queue[Quake]] = set()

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
