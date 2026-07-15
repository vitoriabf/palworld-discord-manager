"""Monitor de inatividade — desliga o servidor vazio, com paranoia saudável.

Regras de ouro (fail-safe):
  * "Não sei quantos jogadores tem" NUNCA conta como "zero jogadores".
  * São necessárias N consultas CONSECUTIVAS com zero jogadores
    (REQUIRED_EMPTY_CHECKS, padrão 3) E o tempo total de vazio
    (EMPTY_SERVER_TIMEOUT_MINUTES) antes de qualquer desligamento.
  * Imediatamente antes de desligar, faz UMA última consulta — se
    alguém entrou nesse meio tempo, aborta (evita condição de corrida).
  * Nunca age durante STARTING / RESTARTING / STOPPING / manutenção.
"""

from __future__ import annotations

import asyncio
import logging

from config import Config
from palworld.player_query import query_player_count
from palworld.rest_api import PalworldRestAPI
from services.server_manager import ServerManager
from services.state_manager import BotState, StateManager

log = logging.getLogger(__name__)


class IdleMonitor:
    def __init__(
        self,
        cfg: Config,
        state: StateManager,
        manager: ServerManager,
        rest_api: PalworldRestAPI | None,
    ) -> None:
        self.cfg = cfg
        self.state = state
        self.manager = manager
        self.rest = rest_api
        self._consecutive_empty = 0
        self._task: asyncio.Task | None = None

    # ------------------------------------------------------------- consulta

    async def _get_player_count(self) -> int | None:
        """Ordem de prioridade: REST API → A2S. None = inconclusivo."""
        if self.rest is not None:
            players = await self.rest.get_players()
            if players is not None:
                return len(players)
        if self.cfg.query_port is not None:
            return await query_player_count(self.cfg.palworld_host, self.cfg.query_port)
        return None

    # ----------------------------------------------------------------- loop

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="idle-monitor")

    def stop_task(self) -> None:
        if self._task:
            self._task.cancel()

    async def _run(self) -> None:
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 — o monitor não pode morrer
                log.exception("Erro no monitor de inatividade: %s", exc)
                await self.state.record_error(f"idle_monitor: {exc}")
            await asyncio.sleep(self.cfg.check_interval_seconds)

    # ----------------------------------------------------------------- tick

    async def tick(self) -> None:
        """Uma rodada de verificação. Separado do loop para ser testável."""
        # 1. Só monitoramos servidor que está (ou deveria estar) online.
        if self.state.state not in (BotState.ONLINE, BotState.EMPTY_COUNTDOWN):
            self._consecutive_empty = 0
            return
        if self.state.maintenance_mode:
            self._consecutive_empty = 0
            return

        # 2. Consulta jogadores.
        count = await self._get_player_count()

        # 3. Inconclusivo → fail-safe: zera tudo e mantém ligado.
        if count is None:
            if self._consecutive_empty > 0 or self.state.state == BotState.EMPTY_COUNTDOWN:
                await self.manager.log_event(
                    "⚠️ Não foi possível confirmar a quantidade de jogadores. "
                    "Por segurança, o desligamento automático foi cancelado."
                )
            self._consecutive_empty = 0
            if self.state.state == BotState.EMPTY_COUNTDOWN:
                await self.state.set_state(BotState.ONLINE)
            await self.state.record_error("Consulta de jogadores inconclusiva")
            return

        # 4. Tem gente → zera contagem.
        if count > 0:
            if self.state.state == BotState.EMPTY_COUNTDOWN:
                await self.state.set_state(BotState.ONLINE)
                await self.manager.log_event(
                    "🎮 Um jogador entrou — contagem de desligamento cancelada."
                )
            self._consecutive_empty = 0
            await self.state.touch_activity()
            return

        # 5. Vazio → incrementa e talvez inicie a contagem visível.
        self._consecutive_empty += 1
        if self.state.state == BotState.ONLINE:
            await self.state.set_state(BotState.EMPTY_COUNTDOWN)
            await self.manager.log_event(
                "🕐 Servidor vazio — contagem de inatividade iniciada "
                f"({self.cfg.empty_timeout_minutes} min)."
            )

        enough_checks = self._consecutive_empty >= self.cfg.required_empty_checks
        enough_time = (
            self.state.seconds_since_activity()
            >= self.cfg.empty_timeout_minutes * 60
        )
        if not (enough_checks and enough_time):
            return

        # 6. Última chance: reconsulta imediatamente antes de agir.
        final_count = await self._get_player_count()
        if final_count is None or final_count > 0:
            self._consecutive_empty = 0
            await self.state.set_state(BotState.ONLINE)
            if final_count:
                await self.state.touch_activity()
            return

        # 7. Confirmado vazio → salvar + desligar via ServerManager.
        await self.manager.log_event(
            f"🌙 O servidor está vazio há {self.cfg.empty_timeout_minutes} minutos. "
            "O mundo será salvo e o servidor, desligado."
        )
        self._consecutive_empty = 0
        await self.manager.stop(requested_by="monitor automático", reason="inatividade")
