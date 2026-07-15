"""Provider via SSH — para quando o Palworld roda em um VPS seu.

Cenário típico: VPS Linux com o servidor gerenciado por systemd
(um arquivo /etc/systemd/system/palworld.service). O bot conecta por
SSH com CHAVE (nunca senha) e executa systemctl start/stop.

Segurança recomendada no VPS:
  - Crie um usuário dedicado (ex.: "palbot") sem shell interativo completo;
  - Autorize apenas a chave pública do bot em ~/.ssh/authorized_keys;
  - No sudoers, permita SOMENTE os comandos exatos:
      palbot ALL=(root) NOPASSWD: /usr/bin/systemctl start palworld, \
                                  /usr/bin/systemctl stop palworld, \
                                  /usr/bin/systemctl restart palworld
"""

from __future__ import annotations

import asyncio
import logging

import asyncssh

from .base import HostingError, HostingProvider, PowerState

log = logging.getLogger(__name__)

_TIMEOUT = 20


class SSHProvider(HostingProvider):
    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        key_path: str,
        start_command: str,
        stop_command: str,
        status_command: str,
    ) -> None:
        self._host = host
        self._port = port
        self._user = user
        self._key_path = key_path
        self._start = start_command
        self._stop = stop_command
        self._status = status_command

    async def _run(self, command: str) -> tuple[int, str]:
        """Abre conexão, executa 1 comando, fecha. Simples e sem estado preso."""
        try:
            async with asyncio.timeout(_TIMEOUT):
                async with asyncssh.connect(
                    self._host,
                    port=self._port,
                    username=self._user,
                    client_keys=[self._key_path],
                    known_hosts=None,  # em produção: fixe o host key!
                ) as conn:
                    result = await conn.run(command, check=False)
                    stdout = (result.stdout or "").strip()
                    return result.exit_status or 0, stdout
        except (OSError, asyncssh.Error, asyncio.TimeoutError) as exc:
            raise HostingError(f"Falha SSH: {exc}") from exc

    async def get_server_status(self) -> PowerState:
        code, out = await self._run(self._status)
        # `systemctl is-active` imprime: active | inactive | activating | deactivating | failed
        mapping = {
            "active": PowerState.RUNNING,
            "activating": PowerState.STARTING,
            "deactivating": PowerState.STOPPING,
            "inactive": PowerState.OFFLINE,
            "failed": PowerState.OFFLINE,
        }
        return mapping.get(out.splitlines()[0] if out else "", PowerState.UNKNOWN)

    async def start_server(self) -> None:
        code, out = await self._run(self._start)
        if code != 0:
            raise HostingError(f"Comando de start falhou (exit {code})")

    async def stop_server(self) -> None:
        code, out = await self._run(self._stop)
        if code != 0:
            raise HostingError(f"Comando de stop falhou (exit {code})")

    async def restart_server(self) -> None:
        await self.stop_server()
        await asyncio.sleep(3)
        await self.start_server()

    async def get_resource_usage(self) -> dict | None:
        return None  # systemd não expõe isso de forma trivial; opcional.
