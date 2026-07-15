"""Máquina de estados do bot, persistida em SQLite.

Dois conceitos-chave aqui:

1. LOCK ASSÍNCRONO (asyncio.Lock): o discord.py processa comandos em
   corrotinas concorrentes. Se dois usuários mandam /ligar no mesmo
   milissegundo, sem lock as duas corrotinas leriam "OFFLINE" e as duas
   chamariam start_server(). Com o lock, a segunda espera a primeira
   terminar — e aí já vê "STARTING" e desiste educadamente.

2. PERSISTÊNCIA: se o bot reiniciar no meio de uma contagem de
   inatividade, ele precisa lembrar disso ao voltar. SQLite (via
   aiosqlite) guarda o mínimo: estado, última atividade, último erro,
   flag de manutenção.
"""

from __future__ import annotations

import asyncio
import time
from enum import Enum
from pathlib import Path

import aiosqlite


class BotState(str, Enum):
    OFFLINE = "OFFLINE"
    STARTING = "STARTING"
    ONLINE = "ONLINE"
    EMPTY_COUNTDOWN = "EMPTY_COUNTDOWN"
    STOPPING = "STOPPING"
    RESTARTING = "RESTARTING"
    ERROR = "ERROR"


_SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class StateManager:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._db: aiosqlite.Connection | None = None
        self._state = BotState.OFFLINE
        # Um único lock protege todas as transições de energia.
        self.power_lock = asyncio.Lock()
        self.maintenance_mode = False
        self.last_activity_ts: float = time.time()

    # ---------- ciclo de vida ----------

    async def open(self) -> None:
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._db_path)
        await self._db.execute(_SCHEMA)
        await self._db.commit()
        # Recupera o que havia antes de um eventual restart do bot.
        self._state = BotState(await self._get("state", BotState.OFFLINE.value))
        self.maintenance_mode = (await self._get("maintenance", "0")) == "1"
        self.last_activity_ts = float(await self._get("last_activity", str(time.time())))

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    # ---------- kv interno ----------

    async def _get(self, key: str, default: str) -> str:
        assert self._db is not None
        async with self._db.execute("SELECT value FROM kv WHERE key = ?", (key,)) as cur:
            row = await cur.fetchone()
        return row[0] if row else default

    async def _set(self, key: str, value: str) -> None:
        assert self._db is not None
        await self._db.execute(
            "INSERT INTO kv(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        await self._db.commit()

    # ---------- API pública ----------

    @property
    def state(self) -> BotState:
        return self._state

    async def set_state(self, new: BotState) -> None:
        self._state = new
        await self._set("state", new.value)

    async def touch_activity(self) -> None:
        """Registra 'houve jogador agora' — zera a contagem de inatividade."""
        self.last_activity_ts = time.time()
        await self._set("last_activity", str(self.last_activity_ts))

    async def set_maintenance(self, on: bool) -> None:
        self.maintenance_mode = on
        await self._set("maintenance", "1" if on else "0")

    async def record_error(self, message: str) -> None:
        await self._set("last_error", f"{time.time()}|{message[:500]}")

    async def record_shutdown(self) -> None:
        await self._set("last_shutdown", str(time.time()))

    def seconds_since_activity(self) -> float:
        return time.time() - self.last_activity_ts
