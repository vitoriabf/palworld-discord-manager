"""Regras de permissão.

Conceito-chave: estas funções recebem objetos "duck-typed" (qualquer coisa
com .roles, .guild_permissions etc.), não tipos do discord.py. Assim os
testes usam objetos falsos simples, sem precisar simular o Discord inteiro.
"""

from __future__ import annotations


def _has_role(member, role_id: int) -> bool:
    return any(getattr(r, "id", None) == role_id for r in getattr(member, "roles", []))


def _is_discord_admin(member) -> bool:
    perms = getattr(member, "guild_permissions", None)
    return bool(perms and getattr(perms, "administrator", False))


def can_start(member, start_role_id: int, admin_role_id: int) -> bool:
    """/ligar: cargo Palworld, cargo admin ou administrador do Discord."""
    return (
        _has_role(member, start_role_id)
        or _has_role(member, admin_role_id)
        or _is_discord_admin(member)
    )


def can_admin(member, admin_role_id: int) -> bool:
    """/desligar e /reiniciar: apenas cargo admin ou administrador do Discord."""
    return _has_role(member, admin_role_id) or _is_discord_admin(member)


def in_allowed_channel(channel_id: int, allowed_channel_id: int) -> bool:
    return channel_id == allowed_channel_id
