"""Fixtures de teste: dublês (mocks) para hospedagem, REST API e config.

Nenhum teste toca rede ou servidor real.
"""

from __future__ import annotations

import asyncio

import pytest

from config import Config
from hosting.base import HostingAuthError, HostingError, HostingProvider, PowerState
from palworld.rest_api import PlayerInfo
from services.state_manager import StateManager


def make_config(**overrides) -> Config:
    base = dict(
        discord_token="x", guild_id=1, channel_id=2, log_channel_id=3,
        start_role_id=4, admin_role_id=5,
        hosting_provider="pterodactyl", hosting_api_url="http://x",
        hosting_api_token="t", hosting_server_id="abc",
        ssh_host="", ssh_port=22, ssh_user="", ssh_key_path="",
        ssh_start_command="", ssh_stop_command="", ssh_status_command="",
        palworld_host="game.example.com", game_port=8211,
        query_port=None, rest_api_url="http://rest", admin_password="pw",
        empty_timeout_minutes=15, check_interval_seconds=60,
        startup_timeout_seconds=5, shutdown_warning_seconds=0,
        required_empty_checks=3,
        db_path=":memory:", heartbeat_path="/tmp/hb-test",
    )
    base.update(overrides)
    return Config(**base)


class FakeProvider(HostingProvider):
    """Hospedagem falsa controlável pelos testes."""

    def __init__(self, initial: PowerState = PowerState.OFFLINE) -> None:
        self.power = initial
        self.start_calls = 0
        self.stop_calls = 0
        self.restart_calls = 0
        self.fail_with: Exception | None = None

    async def get_server_status(self) -> PowerState:
        if self.fail_with:
            raise self.fail_with
        return self.power

    async def start_server(self) -> None:
        if self.fail_with:
            raise self.fail_with
        self.start_calls += 1
        self.power = PowerState.STARTING

    async def stop_server(self) -> None:
        if self.fail_with:
            raise self.fail_with
        self.stop_calls += 1
        self.power = PowerState.OFFLINE

    async def restart_server(self) -> None:
        self.restart_calls += 1
        self.power = PowerState.STARTING

    async def get_resource_usage(self) -> dict | None:
        return None


class FakeRestAPI:
    """REST API falsa: os testes definem a lista de jogadores (ou None)."""

    def __init__(self) -> None:
        self.players: list[PlayerInfo] | None = []
        self.reachable = True
        self.save_ok = True
        self.announces: list[str] = []
        self.saves = 0

    async def is_reachable(self) -> bool:
        return self.reachable

    async def get_players(self):
        return self.players

    async def announce(self, message: str) -> bool:
        self.announces.append(message)
        return True

    async def save_world(self) -> bool:
        self.saves += 1
        return self.save_ok

    async def close(self) -> None:
        pass


class FakeHealthcheck:
    def __init__(self, online: bool = True) -> None:
        self.online = online

    async def is_game_online(self) -> bool:
        return self.online

    async def wait_until_online(self, timeout_seconds: int, poll_seconds: int = 10) -> bool:
        return self.online


class EventCollector:
    """Captura o que o bot mandaria para o canal de logs do Discord."""

    def __init__(self) -> None:
        self.events: list[str] = []

    async def __call__(self, text: str) -> None:
        self.events.append(text)


@pytest.fixture
async def state(tmp_path):
    sm = StateManager(str(tmp_path / "state.db"))
    await sm.open()
    yield sm
    await sm.close()


@pytest.fixture
def fake_provider():
    return FakeProvider()


@pytest.fixture
def fake_rest():
    return FakeRestAPI()


@pytest.fixture
def events():
    return EventCollector()
