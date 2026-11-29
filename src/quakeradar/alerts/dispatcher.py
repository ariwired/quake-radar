import logging
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Protocol

from quakeradar.alerts.notifiers import AlertNotifier
from quakeradar.config import AlertSettings
from quakeradar.domain.quake import Quake
from quakeradar.realtime.broadcaster import QuakeBroadcaster

log = logging.getLogger(__name__)


class AlertDispatcher(Protocol):
    async def dispatch(self, quake: Quake) -> None: ...


class DefaultAlertDispatcher:
    def __init__(
        self,
        broadcaster: QuakeBroadcaster,
        notifiers: Sequence[AlertNotifier],
        settings: AlertSettings,
    ) -> None:
        self._broadcaster = broadcaster
        self._notifiers = notifiers
        self._settings = settings

    async def dispatch(self, quake: Quake) -> None:
        max_age = timedelta(hours=self._settings.max_event_age_hours)
        if datetime.now(UTC) - quake.time > max_age:
            return
        self._broadcaster.publish(quake)
        if quake.mag is None or quake.mag < self._settings.min_magnitude:
            return
        for notifier in self._notifiers:
            try:
                await notifier.notify(quake)
            except Exception as error:
                log.error("%s falhou: %s", type(notifier).__name__, type(error).__name__)
