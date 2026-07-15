"""Testes de permissão: usuário autorizado x não autorizado."""

from bot.permissions import can_admin, can_start, in_allowed_channel


class Role:
    def __init__(self, rid):
        self.id = rid


class Perms:
    def __init__(self, admin=False):
        self.administrator = admin


class Member:
    def __init__(self, roles=(), admin=False):
        self.roles = [Role(r) for r in roles]
        self.guild_permissions = Perms(admin)


START, ADMIN = 100, 200


def test_start_com_cargo_palworld():
    assert can_start(Member(roles=[START]), START, ADMIN)


def test_start_com_cargo_admin():
    assert can_start(Member(roles=[ADMIN]), START, ADMIN)


def test_start_com_admin_do_discord():
    assert can_start(Member(admin=True), START, ADMIN)


def test_start_negado_sem_cargo():
    assert not can_start(Member(roles=[999]), START, ADMIN)


def test_admin_negado_para_cargo_palworld():
    # Quem só tem o cargo de ligar NÃO pode desligar/reiniciar.
    assert not can_admin(Member(roles=[START]), ADMIN)


def test_admin_permitido():
    assert can_admin(Member(roles=[ADMIN]), ADMIN)


def test_canal_autorizado():
    assert in_allowed_channel(42, 42)
    assert not in_allowed_channel(42, 43)
