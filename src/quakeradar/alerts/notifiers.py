import logging
from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import urlsplit

import httpx

from quakeradar.domain.quake import Alert, Quake
from quakeradar.persistence.repository import AlertRepository

log = logging.getLogger(__name__)


class AlertNotifier(Protocol):
    async def notify(self, quake: Quake) -> None: ...


class StoreAlertNotifier:
    def __init__(self, repo: AlertRepository) -> None:
        self._repo = repo

    async def notify(self, quake: Quake) -> None:
        assert quake.mag is not None
        await self._repo.add(Alert(quake.id, quake.mag, quake.place, quake.time, datetime.now(UTC)))


class LogAlertNotifier:
    async def notify(self, quake: Quake) -> None:
        log.warning("Alerta: M %.1f em %s (%s)", quake.mag, quake.place, quake.id)


class WebhookAlertNotifier:
    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        self._http = http
        self._url = url

    async def notify(self, quake: Quake) -> None:
        text = f"Terremoto M {quake.mag:.1f} em {quake.place}"
        if quake.url:
            text += f"\n{quake.url}"
        host = urlsplit(self._url).hostname or ""
        field = "content" if host.endswith(("discord.com", "discordapp.com")) else "text"
        response = await self._http.post(self._url, json={field: text})
        if response.is_error:
            log.error("Webhook respondeu %d", response.status_code)
