"""Ponto de entrada. Monta todas as peças e liga o bot.

Ordem de inicialização:
  config → banco de estado → provider → REST API → healthcheck
  → manager → comandos → monitor de inatividade → heartbeat
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

from bot.commands import setup_commands
from config import Config, ConfigError
from hosting.factory import create_provider
from palworld.healthcheck import GameHealthcheck
from palworld.rest_api import PalworldRestAPI
from services.idle_monitor import IdleMonitor
from services.server_manager import ServerManager
from services.state_manager import StateManager

# Logging para arquivo + console. NUNCA logamos tokens/senhas/headers:
# nenhum logger neste projeto recebe esses valores como argumento.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/bot.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("main")


class PalworldBot(discord.Client):
    def __init__(self, cfg: Config) -> None:
        intents = discord.Intents.default()  # não precisamos de message_content
        super().__init__(intents=intents)
        self.cfg = cfg
        self.tree = app_commands.CommandTree(self)

        self.state = StateManager(cfg.db_path)
        self.provider = create_provider(cfg)
        self.rest_api = (
            PalworldRestAPI(cfg.rest_api_url, cfg.admin_password)
            if cfg.rest_api_url and cfg.admin_password
            else None
        )
        self.health = GameHealthcheck(
            rest_api=self.rest_api,
            query_host=cfg.palworld_host,
            query_port=cfg.query_port,
            provider=self.provider,
        )
        self.manager = ServerManager(
            cfg=cfg,
            provider=self.provider,
            state=self.state,
            healthcheck=self.health,
            rest_api=self.rest_api,
            log_event=self._log_to_discord,
        )
        self.idle_monitor = IdleMonitor(cfg, self.state, self.manager, self.rest_api)
        self._heartbeat_task: asyncio.Task | None = None

    # ------------------------------------------------------------ eventos

    async def setup_hook(self) -> None:
        await self.state.open()
        setup_commands(self.tree, self.cfg, self.manager, self.state)
        await self.tree.sync(guild=discord.Object(id=self.cfg.guild_id))
        self.idle_monitor.start()
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        log.info("Comandos sincronizados; monitor de inatividade ativo.")

    async def on_ready(self) -> None:
        log.info("Bot conectado como %s", self.user)
        # Reconcilia o estado salvo com a realidade da hospedagem:
        try:
            from hosting.base import PowerState
            from services.state_manager import BotState
            power = await self.provider.get_server_status()
            if power == PowerState.RUNNING and self.state.state not in (
                BotState.ONLINE, BotState.EMPTY_COUNTDOWN,
            ):
                await self.state.set_state(BotState.ONLINE)
                await self.state.touch_activity()
            elif power == PowerState.OFFLINE and self.state.state != BotState.OFFLINE:
                await self.state.set_state(BotState.OFFLINE)
        except Exception as exc:  # noqa: BLE001
            log.warning("Não consegui reconciliar o estado inicial: %s", exc)
        await self._log_to_discord(
            "🤖 Bot online. Estado atual: **%s**" % self.state.state.value
        )

    async def close(self) -> None:
        self.idle_monitor.stop_task()
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
        if self.rest_api:
            await self.rest_api.close()
        await self.provider.close()
        await self.state.close()
        await super().close()

    # ---------------------------------------------------------- utilidades

    async def _log_to_discord(self, text: str) -> None:
        """Publica eventos no canal de logs sem nunca derrubar o fluxo."""
        log.info("[evento] %s", text)
        try:
            channel = self.get_channel(self.cfg.log_channel_id) or await self.fetch_channel(
                self.cfg.log_channel_id
            )
            await channel.send(text)
        except Exception as exc:  # noqa: BLE001
            log.warning("Não consegui postar no canal de logs: %s", exc)

    async def _heartbeat_loop(self) -> None:
        """Escreve um timestamp em disco — o healthcheck do Docker lê isso."""
        hb = Path(self.cfg.heartbeat_path)
        hb.parent.mkdir(parents=True, exist_ok=True)
        while True:
            hb.write_text(str(time.time()))
            await asyncio.sleep(30)


def main() -> None:
    load_dotenv()
    Path("logs").mkdir(exist_ok=True)
    try:
        cfg = Config.from_env()
    except ConfigError as exc:
        print(f"ERRO DE CONFIGURAÇÃO: {exc}", file=sys.stderr)
        sys.exit(1)

    bot = PalworldBot(cfg)
    try:
        bot.run(cfg.discord_token, log_handler=None)
    except discord.LoginFailure:
        print(
            "ERRO: o Discord recusou o token (DISCORD_TOKEN inválido). "
            "Gere um novo no Developer Portal.",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
