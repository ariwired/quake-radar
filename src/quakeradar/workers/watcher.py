import asyncio
import logging

from pymongo.errors import OperationFailure

from quakeradar.alerts.dispatcher import AlertDispatcher
from quakeradar.persistence.repository import QuakeRepository

log = logging.getLogger(__name__)

RETRY_DELAY_SECONDS = 5.0
MAX_RETRY_DELAY_SECONDS = 60.0
NOT_REPLICA_SET = 40573


class AlertWatcher:
    def __init__(
        self,
        repo: QuakeRepository,
        dispatcher: AlertDispatcher,
        retry_delay: float = RETRY_DELAY_SECONDS,
        max_retry_delay: float = MAX_RETRY_DELAY_SECONDS,
    ) -> None:
        self._repo = repo
        self._dispatcher = dispatcher
        self._retry_delay = retry_delay
        self._max_retry_delay = max_retry_delay

    async def run(self) -> None:
        delay = self._retry_delay
        while True:
            try:
                async for quake in self._repo.watch_inserts():
                    delay = self._retry_delay
                    try:
                        await self._dispatcher.dispatch(quake)
                    except Exception:
                        log.exception("Falha ao despachar alerta de %s", quake.id)
            except asyncio.CancelledError:
                raise
            except OperationFailure as error:
                if error.code == NOT_REPLICA_SET:
                    log.warning(
                        "Alertas desativados: o MongoDB não está em replica set. "
                        "Nova tentativa em %.0fs",
                        delay,
                    )
                else:
                    log.warning("Change stream interrompido (%s). Nova tentativa em %.0fs",
                                error, delay)
            except Exception:
                log.warning("Change stream interrompido. Nova tentativa em %.0fs", delay,
                            exc_info=True)
            await asyncio.sleep(delay)
            delay = min(delay * 2, self._max_retry_delay)
