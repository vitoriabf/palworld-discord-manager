"""Interface abstrata para provedores de hospedagem.

Conceito-chave: o resto do bot só conhece esta interface. Ele nunca
importa Pterodactyl ou SSH diretamente. Isso é o padrão "Strategy":
trocar de hospedagem = escrever uma classe nova + mudar 1 variável no .env.
"""

from __future__ import annotations

import abc
from enum import Enum


class PowerState(str, Enum):
    """Estado de energia reportado pela HOSPEDAGEM (não pelo jogo)."""

    OFFLINE = "offline"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    UNKNOWN = "unknown"


class HostingError(Exception):
    """Erro genérico da hospedagem (rede, HTTP 5xx...)."""


class HostingAuthError(HostingError):
    """Token inválido ou sem permissão. Não adianta tentar de novo."""


class HostingProvider(abc.ABC):
    """Contrato que toda hospedagem deve cumprir."""

    @abc.abstractmethod
    async def get_server_status(self) -> PowerState:
        """Estado atual segundo o painel da hospedagem."""

    @abc.abstractmethod
    async def start_server(self) -> None:
        """Solicita a inicialização. Não espera ficar online."""

    @abc.abstractmethod
    async def stop_server(self) -> None:
        """Solicita o desligamento gracioso."""

    @abc.abstractmethod
    async def restart_server(self) -> None:
        """Solicita reinicialização."""

    @abc.abstractmethod
    async def get_resource_usage(self) -> dict | None:
        """Uso de CPU/RAM, se o painel expuser. None caso contrário."""

    async def close(self) -> None:  # noqa: B027
        """Libera conexões (sessões HTTP etc.). Sobrescrever se necessário."""
