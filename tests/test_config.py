"""Configuração: fora do desenvolvimento, segredo forte e endereço https do app."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

SEGREDO = "x" * 40


def test_producao_exige_app_https():
    with pytest.raises(ValidationError, match="APP_URL"):
        Settings(env="production", jwt_secret=SEGREDO, app_url="http://localhost:5173")
    ok = Settings(env="production", jwt_secret=SEGREDO, app_url="https://app.exemplo.com.br")
    assert ok.app_url.startswith("https://")


def test_desenvolvimento_aceita_localhost():
    assert Settings(env="development").app_url.startswith("http://localhost")
