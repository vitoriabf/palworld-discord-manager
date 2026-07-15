"""Fábrica de providers — o único lugar que sabe qual classe instanciar."""

from __future__ import annotations

from config import Config

from .base import HostingProvider
from .pterodactyl import PterodactylProvider
from .ssh_provider import SSHProvider


def create_provider(cfg: Config) -> HostingProvider:
    if cfg.hosting_provider == "pterodactyl":
        return PterodactylProvider(
            base_url=cfg.hosting_api_url,
            api_token=cfg.hosting_api_token,
            server_id=cfg.hosting_server_id,
        )
    if cfg.hosting_provider == "ssh":
        return SSHProvider(
            host=cfg.ssh_host,
            port=cfg.ssh_port,
            user=cfg.ssh_user,
            key_path=cfg.ssh_key_path,
            start_command=cfg.ssh_start_command,
            stop_command=cfg.ssh_stop_command,
            status_command=cfg.ssh_status_command,
        )
    raise ValueError(f"Provider desconhecido: {cfg.hosting_provider}")
