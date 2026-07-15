"""Orquestra os fluxos completos de ligar / desligar / reiniciar.

Este módulo é deliberadamente independente do Discord: ele recebe um
callback `log_event(texto)` e não sabe se quem chama é um comando de
barra, o monitor de inatividade ou um teste. Isso é o que torna o
sistema testável com mocks.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from config import Config
from hosting.base import HostingError, HostingProvider, PowerState
from palworld.healthcheck import GameHealthcheck
from palworld.rest_api import PalworldRestAPI
from services.state_manager import BotState, StateManager

log = logging.getLogger(__name__)

LogFn = Callable[[str], Awaitable[None]]


class StartResult(str):
    pass


class ServerManager:
    def __init__(
        self,
        cfg: Config,
        provider: HostingProvider,
        state: StateManager,
        healthcheck: GameHealthcheck,
        rest_api: PalworldRestAPI | None,
        log_event: LogFn,
    ) -> None:
        self.cfg = cfg
        self.provider = provider
        self.state = state
        self.health = healthcheck
        self.rest = rest_api
        self.log_event = log_event

    # ------------------------------------------------------------------ ligar

    async def start(self, requested_by: str) -> str:
        """Retorna uma mensagem de resultado imediato para o usuário.

        A espera até ficar online acontece em background (create_task),
        para o Discord não expirar a interação (limite ~15 min, mas o
        usuário merece resposta em segundos).
        """
        async with self.state.power_lock:
            if self.state.state in (BotState.STARTING, BotState.RESTARTING):
                return "already_starting"
            if self.state.state == BotState.STOPPING:
                return "stopping_now"

            try:
                power = await self.provider.get_server_status()
            except HostingError as exc:
                await self.state.record_error(str(exc))
                return "hosting_error"

            if power in (PowerState.RUNNING, PowerState.STARTING):
                # A hospedagem sabe mais do que nosso estado salvo — confie nela.
                if power == PowerState.RUNNING:
                    await self.state.set_state(BotState.ONLINE)
                    return "already_online"
                await self.state.set_state(BotState.STARTING)
                return "already_starting"

            try:
                await self.provider.start_server()
            except HostingError as exc:
                await self.state.record_error(str(exc))
                await self.state.set_state(BotState.ERROR)
                await self.log_event(f"❌ Falha ao iniciar o servidor: {exc}")
                return "hosting_error"

            await self.state.set_state(BotState.STARTING)
            await self.state.touch_activity()  # reinicia o relógio de inatividade
            await self.log_event(f"🟡 Inicialização solicitada por {requested_by}.")

        # Fora do lock: espera ficar online sem bloquear outros comandos.
        asyncio.create_task(self._wait_online_task())
        return "starting"

    async def _wait_online_task(self) -> None:
        ok = await self.health.wait_until_online(self.cfg.startup_timeout_seconds)
        async with self.state.power_lock:
            if self.state.state != BotState.STARTING:
                return  # alguém desligou/reiniciou no meio; não sobrescreva.
            if ok:
                await self.state.set_state(BotState.ONLINE)
                await self.state.touch_activity()
                await self.log_event(
                    "🟢 O servidor está online e pronto para receber jogadores.\n"
                    f"Endereço: `{self.cfg.public_address}`"
                )
            else:
                await self.state.set_state(BotState.ERROR)
                await self.state.record_error("Timeout aguardando o servidor ficar online")
                await self.log_event(
                    "⚠️ O servidor foi iniciado, mas não respondeu dentro de "
                    f"{self.cfg.startup_timeout_seconds}s. Verifique o painel."
                )

    # --------------------------------------------------------------- desligar

    async def stop(self, requested_by: str, reason: str = "manual") -> str:
        async with self.state.power_lock:
            if self.state.state in (BotState.STOPPING, BotState.OFFLINE):
                return "already_off"

            try:
                power = await self.provider.get_server_status()
            except HostingError as exc:
                await self.state.record_error(str(exc))
                return "hosting_error"
            if power == PowerState.OFFLINE:
                await self.state.set_state(BotState.OFFLINE)
                return "already_off"

            await self.state.set_state(BotState.STOPPING)
            await self.log_event(
                f"🔻 Desligamento solicitado por {requested_by} ({reason})."
            )

            await self._graceful_save_sequence()

            try:
                await self.provider.stop_server()
            except HostingError as exc:
                await self.state.record_error(str(exc))
                await self.state.set_state(BotState.ERROR)
                await self.log_event(f"❌ A hospedagem falhou ao desligar: {exc}")
                return "hosting_error"

            await self.state.set_state(BotState.OFFLINE)
            await self.state.record_shutdown()
            await self.log_event("🔴 Servidor desligado.")
            return "stopped"

    async def _graceful_save_sequence(self) -> None:
        """Avisa jogadores → salva o mundo → espera. Tolera falhas parciais."""
        if self.rest is None:
            return
        await self.rest.announce(
            f"O servidor será desligado em {self.cfg.shutdown_warning_seconds} segundos. "
            "O mundo será salvo."
        )
        await asyncio.sleep(self.cfg.shutdown_warning_seconds)
        saved = await self.rest.save_world()
        if saved:
            await self.log_event("💾 Mundo salvo com sucesso.")
            await asyncio.sleep(5)  # margem para o save concluir em disco
        else:
            await self.log_event(
                "⚠️ Não foi possível confirmar o salvamento do mundo. "
                "Prosseguindo com o desligamento mesmo assim."
            )

    # -------------------------------------------------------------- reiniciar

    async def restart(self, requested_by: str) -> str:
        async with self.state.power_lock:
            if self.state.state in (BotState.STARTING, BotState.RESTARTING, BotState.STOPPING):
                return "busy"
            await self.state.set_state(BotState.RESTARTING)
            await self.log_event(f"🔄 Reinicialização solicitada por {requested_by}.")

            await self._graceful_save_sequence()

            try:
                await self.provider.restart_server()
            except HostingError as exc:
                await self.state.record_error(str(exc))
                await self.state.set_state(BotState.ERROR)
                return "hosting_error"

            await self.state.set_state(BotState.STARTING)
        asyncio.create_task(self._wait_online_task())
        return "restarting"

    # ----------------------------------------------------------------- status

    async def get_status_snapshot(self) -> dict:
        snapshot: dict = {
            "bot_state": self.state.state.value,
            "address": self.cfg.public_address,
            "maintenance": self.state.maintenance_mode,
            "power": None,
            "players": None,
            "resources": None,
        }
        try:
            snapshot["power"] = (await self.provider.get_server_status()).value
            snapshot["resources"] = await self.provider.get_resource_usage()
        except HostingError:
            snapshot["power"] = "indisponível"
        if self.rest is not None and self.state.state in (
            BotState.ONLINE, BotState.EMPTY_COUNTDOWN,
        ):
            players = await self.rest.get_players()
            if players is not None:
                snapshot["players"] = [p.name for p in players]
        return snapshot
