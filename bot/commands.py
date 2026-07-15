"""Comandos de barra (/ligar, /status, /desligar, /reiniciar, /jogadores).

Padrões usados:
  * `interaction.response.defer()` — o Discord exige resposta em 3s;
    como falamos com APIs externas, deferimos e respondemos com followup.
  * `ephemeral=True` para negações de permissão (só o autor vê).
  * Rate limit simples por usuário para evitar spam.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

import discord
from discord import app_commands

from bot import messages as msg
from bot.permissions import can_admin, can_start, in_allowed_channel
from config import Config
from services.server_manager import ServerManager
from services.state_manager import BotState, StateManager

log = logging.getLogger(__name__)

_RATE_LIMIT_SECONDS = 10


class _RateLimiter:
    def __init__(self, cooldown: float) -> None:
        self._cooldown = cooldown
        self._last: dict[int, float] = {}

    def allow(self, user_id: int) -> bool:
        now = time.monotonic()
        if now - self._last.get(user_id, 0.0) < self._cooldown:
            return False
        self._last[user_id] = now
        return True


def setup_commands(
    tree: app_commands.CommandTree,
    cfg: Config,
    manager: ServerManager,
    state: StateManager,
) -> None:
    guild = discord.Object(id=cfg.guild_id)
    limiter = _RateLimiter(_RATE_LIMIT_SECONDS)

    async def _deny(interaction: discord.Interaction, text: str) -> None:
        await interaction.response.send_message(text, ephemeral=True)
        await manager.log_event(
            f"🚫 {interaction.user.mention} tentou usar "
            f"`/{interaction.command.name}` sem permissão."
        )

    # ------------------------------------------------------------- /ligar

    @tree.command(name="ligar", description="Liga o servidor de Palworld", guild=guild)
    async def ligar(interaction: discord.Interaction) -> None:
        if not can_start(interaction.user, cfg.start_role_id, cfg.admin_role_id):
            await _deny(interaction, msg.NO_PERMISSION)
            return
        if not limiter.allow(interaction.user.id):
            await interaction.response.send_message(msg.RATE_LIMITED, ephemeral=True)
            return

        await interaction.response.defer()
        result = await manager.start(requested_by=interaction.user.mention)
        replies = {
            "starting": msg.STARTING.format(user=interaction.user.mention),
            "already_online": msg.ALREADY_ONLINE.format(address=cfg.public_address),
            "already_starting": msg.ALREADY_STARTING,
            "stopping_now": msg.STOPPING_NOW,
            "hosting_error": msg.HOSTING_ERROR,
        }
        await interaction.followup.send(replies.get(result, msg.HOSTING_ERROR))

    # ------------------------------------------------------------ /status

    @tree.command(name="status", description="Mostra o status do servidor", guild=guild)
    async def status(interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        snap = await manager.get_status_snapshot()

        emoji, label = msg.STATE_LABELS.get(snap["bot_state"], ("❓", snap["bot_state"]))
        players_line = ""
        if snap["players"] is not None:
            players_line = f"Jogadores: **{len(snap['players'])}**\n"
        uptime_line = ""
        res = snap.get("resources") or {}
        if res.get("uptime_seconds"):
            mins = res["uptime_seconds"] // 60
            uptime_line = f"Tempo ligado: ~{mins // 60}h{mins % 60:02d}min\n"
        maintenance_line = "🔧 **Manutenção manual em andamento**\n" if snap["maintenance"] else ""

        await interaction.followup.send(
            msg.STATUS_TEMPLATE.format(
                emoji=emoji,
                state_label=label,
                address=snap["address"],
                players_line=players_line,
                uptime_line=uptime_line,
                maintenance_line=maintenance_line,
            )
        )

    # ---------------------------------------------------------- /desligar

    @tree.command(name="desligar", description="Desliga o servidor (admin)", guild=guild)
    async def desligar(interaction: discord.Interaction) -> None:
        if not can_admin(interaction.user, cfg.admin_role_id):
            await _deny(interaction, msg.NO_PERMISSION)
            return
        if not limiter.allow(interaction.user.id):
            await interaction.response.send_message(msg.RATE_LIMITED, ephemeral=True)
            return

        await interaction.response.defer()
        await interaction.followup.send(msg.STOP_STARTED)
        result = await manager.stop(requested_by=interaction.user.mention)
        replies = {
            "stopped": msg.STOPPED,
            "already_off": msg.ALREADY_OFF,
            "hosting_error": msg.HOSTING_ERROR,
        }
        await interaction.followup.send(replies.get(result, msg.HOSTING_ERROR))

    # --------------------------------------------------------- /reiniciar

    @tree.command(name="reiniciar", description="Reinicia o servidor (admin)", guild=guild)
    async def reiniciar(interaction: discord.Interaction) -> None:
        if not can_admin(interaction.user, cfg.admin_role_id):
            await _deny(interaction, msg.NO_PERMISSION)
            return
        if not limiter.allow(interaction.user.id):
            await interaction.response.send_message(msg.RATE_LIMITED, ephemeral=True)
            return

        await interaction.response.defer()
        result = await manager.restart(requested_by=interaction.user.mention)
        replies = {
            "restarting": msg.RESTARTING,
            "busy": msg.BUSY,
            "hosting_error": msg.HOSTING_ERROR,
        }
        await interaction.followup.send(replies.get(result, msg.HOSTING_ERROR))

    # --------------------------------------------------------- /jogadores

    @tree.command(name="jogadores", description="Lista os jogadores online", guild=guild)
    async def jogadores(interaction: discord.Interaction) -> None:
        if not in_allowed_channel(interaction.channel_id or 0, cfg.channel_id):
            await interaction.response.send_message(msg.WRONG_CHANNEL, ephemeral=True)
            return

        await interaction.response.defer()
        now = datetime.now(timezone.utc).strftime("%H:%M UTC")

        if manager.rest is None or state.state not in (
            BotState.ONLINE, BotState.EMPTY_COUNTDOWN,
        ):
            await interaction.followup.send(msg.PLAYERS_UNAVAILABLE)
            return

        players = await manager.rest.get_players()
        if players is None:
            await interaction.followup.send(msg.PLAYERS_UNAVAILABLE)
        elif not players:
            await interaction.followup.send(msg.PLAYERS_NONE.format(time=now))
        else:
            # Apenas nome e nível — nunca Steam ID nem IP.
            names = "\n".join(f"• {p.name} (nível {p.level})" for p in players)
            await interaction.followup.send(
                msg.PLAYERS_LIST.format(count=len(players), names=names, time=now)
            )
