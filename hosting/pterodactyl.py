"""Provider para painéis Pterodactyl (e forks compatíveis: WISP, Pelican, Jexactyl).

Usa exclusivamente a Client API documentada oficialmente:
https://pterodactyl.io  →  /api/client/servers/{id}/...

Autenticação: chave de API de CLIENTE (começa com "ptlc_"), gerada em
Painel → Account → API Credentials. NUNCA use a Application API key aqui.
"""

from __future__ import annotations

import asyncio
import logging

import aiohttp

from .base import HostingAuthError, HostingError, HostingProvider, PowerState

log = logging.getLogger(__name__)

# Mapeia os estados do Pterodactyl para o nosso enum neutro.
_STATE_MAP = {
    "offline": PowerState.OFFLINE,
    "starting": PowerState.STARTING,
    "running": PowerState.RUNNING,
    "stopping": PowerState.STOPPING,
}

_TIMEOUT = aiohttp.ClientTimeout(total=15)
_MAX_RETRIES = 3


class PterodactylProvider(HostingProvider):
    def __init__(self, base_url: str, api_token: str, server_id: str) -> None:
        self._base = base_url.rstrip("/")
        self._server_id = server_id
        # O token vive só na memória do header; nunca é logado.
        self._headers = {
            "Authorization": f"Bearer {api_token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers=self._headers, timeout=_TIMEOUT
            )
        return self._session

    async def _request(self, method: str, path: str, **kwargs) -> dict | None:
        """Requisição com retry exponencial (1s, 2s, 4s) para erros transitórios.

        Conceito-chave: erros 401/403 NÃO recebem retry — token errado não
        conserta sozinho. Erros de rede e 5xx recebem, porque são transitórios.
        """
        url = f"{self._base}/api/client/servers/{self._server_id}{path}"
        last_error: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                session = await self._get_session()
                async with session.request(method, url, **kwargs) as resp:
                    if resp.status in (401, 403):
                        raise HostingAuthError(
                            "A hospedagem recusou o token da API "
                            f"(HTTP {resp.status}). Verifique HOSTING_API_TOKEN."
                        )
                    if resp.status == 204:
                        return None
                    if resp.status >= 500:
                        raise HostingError(f"Painel retornou HTTP {resp.status}")
                    if resp.status >= 400:
                        raise HostingError(
                            f"Requisição rejeitada pelo painel (HTTP {resp.status})"
                        )
                    return await resp.json()
            except HostingAuthError:
                raise  # sem retry
            except (aiohttp.ClientError, asyncio.TimeoutError, HostingError) as exc:
                last_error = exc
                wait = 2**attempt
                log.warning(
                    "Falha na hospedagem (tentativa %d/%d): %s — aguardando %ss",
                    attempt + 1, _MAX_RETRIES, exc, wait,
                )
                await asyncio.sleep(wait)
        raise HostingError(f"Hospedagem inacessível após {_MAX_RETRIES} tentativas: {last_error}")

    async def get_server_status(self) -> PowerState:
        data = await self._request("GET", "/resources")
        state = (data or {}).get("attributes", {}).get("current_state", "")
        return _STATE_MAP.get(state, PowerState.UNKNOWN)

    async def _power(self, signal: str) -> None:
        await self._request("POST", "/power", json={"signal": signal})

    async def start_server(self) -> None:
        await self._power("start")

    async def stop_server(self) -> None:
        await self._power("stop")

    async def restart_server(self) -> None:
        await self._power("restart")

    async def get_resource_usage(self) -> dict | None:
        data = await self._request("GET", "/resources")
        res = (data or {}).get("attributes", {}).get("resources", {})
        if not res:
            return None
        return {
            "memory_mb": round(res.get("memory_bytes", 0) / 1024 / 1024),
            "cpu_percent": res.get("cpu_absolute", 0),
            "uptime_seconds": round(res.get("uptime", 0) / 1000),
        }

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
