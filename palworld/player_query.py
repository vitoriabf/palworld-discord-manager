"""Fallback: contagem de jogadores via protocolo Steam A2S_INFO (UDP).

Só entra em ação se a REST API não estiver configurada/acessível.
Retorna apenas a CONTAGEM (o A2S_INFO não lista nomes de forma
confiável no Palworld). Implementação mínima do protocolo Valve:
https://developer.valvesoftware.com/wiki/Server_queries
"""

from __future__ import annotations

import asyncio
import logging
import struct

log = logging.getLogger(__name__)

_A2S_INFO = b"\xff\xff\xff\xffTSource Engine Query\x00"
_TIMEOUT = 5.0


class _A2SProtocol(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.response: asyncio.Future[bytes] = asyncio.get_event_loop().create_future()

    def datagram_received(self, data: bytes, addr) -> None:
        if not self.response.done():
            self.response.set_result(data)

    def error_received(self, exc: Exception) -> None:
        if not self.response.done():
            self.response.set_exception(exc)


async def _query_once(host: str, port: int, payload: bytes) -> bytes:
    loop = asyncio.get_event_loop()
    transport, protocol = await loop.create_datagram_endpoint(
        _A2SProtocol, remote_addr=(host, port)
    )
    try:
        transport.sendto(payload)
        return await asyncio.wait_for(protocol.response, timeout=_TIMEOUT)
    finally:
        transport.close()


async def query_player_count(host: str, port: int) -> int | None:
    """Número de jogadores via A2S, ou None se não foi possível confirmar."""
    try:
        data = await _query_once(host, port, _A2S_INFO)

        # O servidor pode exigir um "challenge": responde 0x41 + 4 bytes
        # que devem ser reenviados anexados à consulta original.
        if len(data) >= 9 and data[4] == 0x41:
            challenge = data[5:9]
            data = await _query_once(host, port, _A2S_INFO + challenge)

        if len(data) < 6 or data[4] != 0x49:  # 0x49 = resposta A2S_INFO
            return None

        # Formato: header(5) + protocol(1) + 4 strings terminadas em \0
        # + appid(2) + players(1) + ...
        offset = 6
        for _ in range(4):  # nome, mapa, pasta, jogo
            end = data.index(b"\x00", offset)
            offset = end + 1
        offset += 2  # pula o app id (int16)
        (players,) = struct.unpack_from("B", data, offset)
        return int(players)
    except (OSError, asyncio.TimeoutError, ValueError, struct.error) as exc:
        log.debug("Consulta A2S falhou: %s", exc)
        return None
