"""Config: variáveis obrigatórias ausentes devem falhar com mensagem clara."""

import pytest

from config import Config, ConfigError


def test_faltando_variaveis(monkeypatch):
    for var in list(__import__("os").environ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("HOSTING_PROVIDER", "pterodactyl")
    with pytest.raises(ConfigError) as exc:
        Config.from_env()
    assert "DISCORD_TOKEN" in str(exc.value)


def test_provider_invalido(monkeypatch):
    monkeypatch.setenv("HOSTING_PROVIDER", "cpanel")
    with pytest.raises(ConfigError):
        Config.from_env()


def test_config_completa(monkeypatch):
    env = {
        "HOSTING_PROVIDER": "pterodactyl",
        "DISCORD_TOKEN": "t", "DISCORD_GUILD_ID": "1", "DISCORD_CHANNEL_ID": "2",
        "DISCORD_LOG_CHANNEL_ID": "3", "DISCORD_START_ROLE_ID": "4",
        "DISCORD_ADMIN_ROLE_ID": "5", "HOSTING_API_URL": "http://x",
        "HOSTING_API_TOKEN": "tok", "HOSTING_SERVER_ID": "abc",
        "PALWORLD_HOST": "h",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    cfg = Config.from_env()
    assert cfg.public_address == "h:8211"
    assert cfg.empty_timeout_minutes == 15
