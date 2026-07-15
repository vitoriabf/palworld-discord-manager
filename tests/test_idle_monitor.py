"""Monitor de inatividade: o coração fail-safe do sistema."""

import time

import pytest

from hosting.base import PowerState
from services.idle_monitor import IdleMonitor
from services.server_manager import ServerManager
from services.state_manager import BotState
from tests.conftest import FakeHealthcheck, make_config


def build(state, fake_provider, fake_rest, events, timeout_min=0, checks=3):
    cfg = make_config(empty_timeout_minutes=timeout_min, required_empty_checks=checks)
    mgr = ServerManager(
        cfg=cfg, provider=fake_provider, state=state,
        healthcheck=FakeHealthcheck(), rest_api=fake_rest, log_event=events,
    )
    return IdleMonitor(cfg, state, mgr, fake_rest), mgr


async def _make_idle(state, minutes_ago=20):
    state.last_activity_ts = time.time() - minutes_ago * 60


async def test_nao_desliga_enquanto_inicia(state, fake_provider, fake_rest, events):
    await state.set_state(BotState.STARTING)
    fake_rest.players = []
    mon, _ = build(state, fake_provider, fake_rest, events)
    await mon.tick()
    assert fake_provider.stop_calls == 0


async def test_jogadores_online_zera_contagem(state, fake_provider, fake_rest, events):
    from palworld.rest_api import PlayerInfo
    await state.set_state(BotState.EMPTY_COUNTDOWN)
    fake_rest.players = [PlayerInfo(name="Ana", level=10)]
    mon, _ = build(state, fake_provider, fake_rest, events)
    mon._consecutive_empty = 2
    await mon.tick()
    assert mon._consecutive_empty == 0
    assert state.state == BotState.ONLINE
    assert any("cancelada" in e for e in events.events)


async def test_api_indisponivel_e_fail_safe(state, fake_provider, fake_rest, events):
    """None ≠ zero: com API fora do ar, NUNCA desligar."""
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.EMPTY_COUNTDOWN)
    await _make_idle(state)
    fake_rest.players = None  # inconclusivo
    mon, _ = build(state, fake_provider, fake_rest, events)
    mon._consecutive_empty = 5
    await mon.tick()
    assert fake_provider.stop_calls == 0
    assert mon._consecutive_empty == 0
    assert state.state == BotState.ONLINE


async def test_desligamento_apos_3_checagens_vazias(state, fake_provider, fake_rest, events):
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.ONLINE)
    await _make_idle(state)
    fake_rest.players = []
    mon, _ = build(state, fake_provider, fake_rest, events, timeout_min=0)

    await mon.tick()  # 1ª vazia → inicia contagem
    assert state.state == BotState.EMPTY_COUNTDOWN
    assert fake_provider.stop_calls == 0
    await mon.tick()  # 2ª vazia → ainda não
    assert fake_provider.stop_calls == 0
    await mon.tick()  # 3ª vazia → desliga
    assert fake_provider.stop_calls == 1
    assert fake_rest.saves == 1
    assert state.state == BotState.OFFLINE


async def test_tempo_insuficiente_nao_desliga(state, fake_provider, fake_rest, events):
    """3 checagens vazias mas só 1 min de inatividade (timeout=15) → mantém ligado."""
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.ONLINE)
    await _make_idle(state, minutes_ago=1)
    fake_rest.players = []
    mon, _ = build(state, fake_provider, fake_rest, events, timeout_min=15)
    for _ in range(5):
        await mon.tick()
    assert fake_provider.stop_calls == 0


async def test_jogador_entra_na_ultima_reconsulta(state, fake_provider, fake_rest, events):
    """Condição de corrida: alguém loga entre a 3ª checagem e o desligamento."""
    from palworld.rest_api import PlayerInfo
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.ONLINE)
    await _make_idle(state)
    mon, _ = build(state, fake_provider, fake_rest, events, timeout_min=0)

    fake_rest.players = []
    await mon.tick()
    await mon.tick()

    # Na 3ª rodada, a 1ª consulta vê vazio, mas a reconsulta final vê 1 jogador.
    calls = {"n": 0}
    original = fake_rest.get_players

    async def flaky():
        calls["n"] += 1
        if calls["n"] >= 2:
            return [PlayerInfo(name="Bruno", level=5)]
        return []

    fake_rest.get_players = flaky
    await mon.tick()
    assert fake_provider.stop_calls == 0
    assert state.state == BotState.ONLINE


async def test_manutencao_bloqueia_desligamento(state, fake_provider, fake_rest, events):
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.ONLINE)
    await state.set_maintenance(True)
    await _make_idle(state)
    fake_rest.players = []
    mon, _ = build(state, fake_provider, fake_rest, events, timeout_min=0)
    for _ in range(5):
        await mon.tick()
    assert fake_provider.stop_calls == 0
