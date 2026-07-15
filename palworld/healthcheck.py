"""Verifica se o servidor de jogo está DE VERDADE acessível.

Conceito-chave: a hospedagem dizer "running" significa apenas que o
PROCESSO subiu. O Palworld demora 1–3 minutos carregando o mundo antes
de aceitar conexões. Este módulo fecha essa lacuna.

Estratégia em ordem de confiabilidade:
  1. REST API respondeu → online com certeza.
  2. A2S respondeu → online com certeza.
  3. Nada configurado → fallback: hospedagem em "running" há N segundos.
"""

from __future__ import annotations

import asyncio
import logging
import time

from hosting.base import HostingProvider, PowerState
from palworld.player_query import query_player_count
from palworld.rest_api import PalworldRestAPI

log = logging.getLogger(__name__)

# Sem REST/A2S, consideramos online após este tempo contínuo em "running".
_FALLBACK_GRACE_SECONDS = 120


class GameHealthcheck:
    def __init__(
        self,
        rest_api: PalworldRestAPI | None,
        query_host: str,
        query_port: int | None,
        provider: HostingProvider,
    ) -> None:
        self._rest = rest_api
        self._host = query_host
        self._query_port = query_port
        self._provider = provider
        self._running_since: float | None = None

    async def is_game_online(self) -> bool:
        if self._rest is not None and await self._rest.is_reachable():
            return True
        if self._query_port is not None:
            count = await query_player_count(self._host, self._query_port)
            if count is not None:
                return True
        # Fallback conservador baseado só no estado da hospedagem:
        state = await self._provider.get_server_status()
        now = time.monotonic()
        if state == PowerState.RUNNING:
            if self._running_since is None:
                self._running_since = now
            return (now - self._running_since) >= _FALLBACK_GRACE_SECONDS
        self._running_since = None
        return False

    async def wait_until_online(self, timeout_seconds: int, poll_seconds: int = 10) -> bool:
        """Espera o servidor ficar acessível. True = pronto; False = timeout."""
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            try:
                if await self.is_game_online():
                    return True
            except Exception as exc:  # noqa: BLE001 — nunca derrubar o loop de espera
                log.warning("Healthcheck com erro (seguindo em frente): %s", exc)
            await asyncio.sleep(poll_seconds)
        return False
