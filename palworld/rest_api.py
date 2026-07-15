"""Cliente da REST API oficial do Palworld.

Habilitada no servidor via PalWorldSettings.ini:
    RESTAPIEnabled=True
    RESTAPIPort=8212
    AdminPassword="..."

Autenticação: HTTP Basic com usuário fixo "admin" e a AdminPassword.

⚠️ SEGURANÇA: esta API dá controle administrativo do servidor.
NUNCA exponha a porta 8212 publicamente. Acesse via rede privada da
hospedagem, VPN (Tailscale/WireGuard), túnel SSH ou firewall com
allowlist de IPs. Veja o README, seção "Protegendo a REST API".
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import aiohttp

log = logging.getLogger(__name__)

_TIMEOUT = aiohttp.ClientTimeout(total=10)


@dataclass(frozen=True)
class PlayerInfo:
    name: str
    level: int
    # Steam ID e IP existem na resposta da API, mas NÃO são armazenados
    # aqui de propósito: nada de dado privado circula pelo Discord.


class PalworldRestAPI:
    def __init__(self, base_url: str, admin_password: str) -> None:
        self._base = base_url.rstrip("/")
        self._auth = aiohttp.BasicAuth("admin", admin_password)
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(auth=self._auth, timeout=_TIMEOUT)
        return self._session

    async def _request(self, method: str, path: str, json: dict | None = None) -> dict | None:
        session = await self._get_session()
        url = f"{self._base}/v1/api{path}"
        async with session.request(method, url, json=json) as resp:
            resp.raise_for_status()
            if resp.content_type == "application/json":
                return await resp.json()
            return None

    async def is_reachable(self) -> bool:
        """True se a API respondeu — usado como healthcheck do jogo."""
        try:
            await self._request("GET", "/info")
            return True
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return False

    async def get_players(self) -> list[PlayerInfo] | None:
        """Lista de jogadores, ou None se a consulta falhou.

        Conceito-chave (fail-safe): retornar None ≠ retornar [].
        [] significa "confirmei: servidor vazio".
        None significa "não sei" — e o monitor NUNCA desliga sem saber.
        """
        try:
            data = await self._request("GET", "/players")
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            log.warning("Consulta de jogadores falhou: %s", exc)
            return None
        players = (data or {}).get("players", [])
        return [
            PlayerInfo(name=p.get("name", "?"), level=int(p.get("level", 0)))
            for p in players
        ]

    async def announce(self, message: str) -> bool:
        try:
            await self._request("POST", "/announce", json={"message": message})
            return True
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            log.warning("Announce falhou: %s", exc)
            return False

    async def save_world(self) -> bool:
        try:
            await self._request("POST", "/save")
            return True
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            log.error("Salvamento do mundo falhou: %s", exc)
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
