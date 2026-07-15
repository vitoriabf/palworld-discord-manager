"""Configuração central do bot.

Conceito-chave: em vez de espalhar os.getenv() pelo código, tudo é lido
UMA vez, validado, e congelado em um dataclass imutável (frozen=True).
Se faltar algo obrigatório, o bot falha imediatamente na inicialização
com uma mensagem clara — nunca no meio da madrugada com um erro obscuro.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


class ConfigError(Exception):
    """Erro de configuração — lista todas as variáveis faltantes de uma vez."""


def _required(name: str, missing: list[str]) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        missing.append(name)
    return value


def _optional_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} deve ser um número inteiro, recebi: {raw!r}") from exc


def _required_int(name: str, missing: list[str]) -> int:
    raw = _required(name, missing)
    if not raw:
        return 0
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} deve ser um número inteiro, recebi: {raw!r}") from exc


@dataclass(frozen=True)
class Config:
    # Discord
    discord_token: str
    guild_id: int
    channel_id: int
    log_channel_id: int
    start_role_id: int
    admin_role_id: int

    # Hospedagem
    hosting_provider: str          # "pterodactyl" ou "ssh"
    hosting_api_url: str
    hosting_api_token: str
    hosting_server_id: str

    # SSH (usado apenas se hosting_provider == "ssh")
    ssh_host: str
    ssh_port: int
    ssh_user: str
    ssh_key_path: str
    ssh_start_command: str
    ssh_stop_command: str
    ssh_status_command: str

    # Palworld
    palworld_host: str
    game_port: int
    query_port: int | None
    rest_api_url: str | None
    admin_password: str | None

    # Comportamento
    empty_timeout_minutes: int
    check_interval_seconds: int
    startup_timeout_seconds: int
    shutdown_warning_seconds: int
    required_empty_checks: int

    # Persistência
    db_path: str
    heartbeat_path: str

    @classmethod
    def from_env(cls) -> "Config":
        missing: list[str] = []

        provider = os.getenv("HOSTING_PROVIDER", "").strip().lower()
        if provider not in ("pterodactyl", "ssh"):
            raise ConfigError(
                "HOSTING_PROVIDER deve ser 'pterodactyl' ou 'ssh'. "
                f"Recebi: {provider!r}"
            )

        cfg = cls(
            discord_token=_required("DISCORD_TOKEN", missing),
            guild_id=_required_int("DISCORD_GUILD_ID", missing),
            channel_id=_required_int("DISCORD_CHANNEL_ID", missing),
            log_channel_id=_required_int("DISCORD_LOG_CHANNEL_ID", missing),
            start_role_id=_required_int("DISCORD_START_ROLE_ID", missing),
            admin_role_id=_required_int("DISCORD_ADMIN_ROLE_ID", missing),
            hosting_provider=provider,
            hosting_api_url=(
                _required("HOSTING_API_URL", missing) if provider == "pterodactyl"
                else os.getenv("HOSTING_API_URL", "")
            ),
            hosting_api_token=(
                _required("HOSTING_API_TOKEN", missing) if provider == "pterodactyl"
                else os.getenv("HOSTING_API_TOKEN", "")
            ),
            hosting_server_id=(
                _required("HOSTING_SERVER_ID", missing) if provider == "pterodactyl"
                else os.getenv("HOSTING_SERVER_ID", "")
            ),
            ssh_host=(
                _required("SSH_HOST", missing) if provider == "ssh"
                else os.getenv("SSH_HOST", "")
            ),
            ssh_port=_optional_int("SSH_PORT", 22),
            ssh_user=(
                _required("SSH_USER", missing) if provider == "ssh"
                else os.getenv("SSH_USER", "")
            ),
            ssh_key_path=(
                _required("SSH_KEY_PATH", missing) if provider == "ssh"
                else os.getenv("SSH_KEY_PATH", "")
            ),
            ssh_start_command=os.getenv(
                "SSH_START_COMMAND", "sudo systemctl start palworld"
            ),
            ssh_stop_command=os.getenv(
                "SSH_STOP_COMMAND", "sudo systemctl stop palworld"
            ),
            ssh_status_command=os.getenv(
                "SSH_STATUS_COMMAND", "systemctl is-active palworld"
            ),
            palworld_host=_required("PALWORLD_HOST", missing),
            game_port=_optional_int("PALWORLD_GAME_PORT", 8211),
            query_port=(
                int(q) if (q := os.getenv("PALWORLD_QUERY_PORT", "").strip()) else None
            ),
            rest_api_url=os.getenv("PALWORLD_REST_API_URL", "").strip() or None,
            admin_password=os.getenv("PALWORLD_ADMIN_PASSWORD", "").strip() or None,
            empty_timeout_minutes=_optional_int("EMPTY_SERVER_TIMEOUT_MINUTES", 15),
            check_interval_seconds=_optional_int("PLAYER_CHECK_INTERVAL_SECONDS", 60),
            startup_timeout_seconds=_optional_int("STARTUP_TIMEOUT_SECONDS", 300),
            shutdown_warning_seconds=_optional_int("SHUTDOWN_WARNING_SECONDS", 30),
            required_empty_checks=_optional_int("REQUIRED_EMPTY_CHECKS", 3),
            db_path=os.getenv("DB_PATH", "data/state.db"),
            heartbeat_path=os.getenv("HEARTBEAT_PATH", "data/heartbeat"),
        )

        if missing:
            raise ConfigError(
                "Variáveis de ambiente obrigatórias ausentes: " + ", ".join(missing)
            )
        return cfg

    @property
    def public_address(self) -> str:
        """Endereço mostrado aos jogadores no Discord."""
        return f"{self.palworld_host}:{self.game_port}"
