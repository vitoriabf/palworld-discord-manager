"""Fluxos de ligar/desligar/reiniciar com hospedagem falsa."""

import asyncio

import pytest

from hosting.base import HostingAuthError, HostingError, PowerState
from services.server_manager import ServerManager
from services.state_manager import BotState
from tests.conftest import FakeHealthcheck, make_config


def build_manager(state, fake_provider, fake_rest, events, online=True):
    return ServerManager(
        cfg=make_config(),
        provider=fake_provider,
        state=state,
        healthcheck=FakeHealthcheck(online=online),
        rest_api=fake_rest,
        log_event=events,
    )


async def test_ligar_servidor_desligado(state, fake_provider, fake_rest, events):
    mgr = build_manager(state, fake_provider, fake_rest, events)
    result = await mgr.start("@teste")
    assert result == "starting"
    assert fake_provider.start_calls == 1
    await asyncio.sleep(0.05)  # deixa a task de espera concluir
    assert state.state == BotState.ONLINE


async def test_ligar_servidor_ja_ligado(state, fake_provider, fake_rest, events):
    fake_provider.power = PowerState.RUNNING
    mgr = build_manager(state, fake_provider, fake_rest, events)
    result = await mgr.start("@teste")
    assert result == "already_online"
    assert fake_provider.start_calls == 0


async def test_falha_de_autenticacao(state, fake_provider, fake_rest, events):
    fake_provider.fail_with = HostingAuthError("token recusado")
    mgr = build_manager(state, fake_provider, fake_rest, events)
    result = await mgr.start("@teste")
    assert result == "hosting_error"


async def test_timeout_da_hospedagem(state, fake_provider, fake_rest, events):
    fake_provider.fail_with = HostingError("timeout")
    mgr = build_manager(state, fake_provider, fake_rest, events)
    assert await mgr.start("@t") == "hosting_error"
    # Para o stop, o servidor precisa estar ONLINE (senão a resposta correta
    # é "already_off", sem nem consultar a hospedagem).
    await state.set_state(BotState.ONLINE)
    assert await mgr.stop("@t") == "hosting_error"


async def test_dois_ligar_simultaneos(state, fake_provider, fake_rest, events):
    """O lock garante que só UMA inicialização acontece."""
    mgr = build_manager(state, fake_provider, fake_rest, events, online=False)
    r1, r2 = await asyncio.gather(mgr.start("@a"), mgr.start("@b"))
    assert sorted([r1, r2]) == ["already_starting", "starting"]
    assert fake_provider.start_calls == 1


async def test_desligar_com_salvamento(state, fake_provider, fake_rest, events):
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.ONLINE)
    mgr = build_manager(state, fake_provider, fake_rest, events)
    result = await mgr.stop("@admin")
    assert result == "stopped"
    assert fake_rest.saves == 1          # mundo salvo
    assert fake_rest.announces           # jogadores avisados
    assert fake_provider.stop_calls == 1
    assert state.state == BotState.OFFLINE


async def test_desligar_ja_desligado(state, fake_provider, fake_rest, events):
    mgr = build_manager(state, fake_provider, fake_rest, events)
    assert await mgr.stop("@admin") == "already_off"


async def test_salvamento_falha_mas_desliga(state, fake_provider, fake_rest, events):
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.ONLINE)
    fake_rest.save_ok = False
    mgr = build_manager(state, fake_provider, fake_rest, events)
    assert await mgr.stop("@admin") == "stopped"
    assert any("salvamento" in e.lower() for e in events.events)


async def test_reiniciar(state, fake_provider, fake_rest, events):
    fake_provider.power = PowerState.RUNNING
    await state.set_state(BotState.ONLINE)
    mgr = build_manager(state, fake_provider, fake_rest, events)
    assert await mgr.restart("@admin") == "restarting"
    assert fake_provider.restart_calls == 1
    await asyncio.sleep(0.05)
    assert state.state == BotState.ONLINE


async def test_desligar_durante_inicializacao(state, fake_provider, fake_rest, events):
    """Admin usa /desligar enquanto inicia: permitido, mas serializado pelo lock."""
    fake_provider.power = PowerState.STARTING
    await state.set_state(BotState.STARTING)
    mgr = build_manager(state, fake_provider, fake_rest, events)
    result = await mgr.stop("@admin")
    assert result == "stopped"
