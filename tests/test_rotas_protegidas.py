"""Toda rota do app exige login, menos as poucas que existem justamente para entrar."""

import pytest

from app.main import app
from app.shared.permissoes import MATRIZ, Acao

PUBLICAS = {"/health", "/auth/login", "/auth/refresh", "/auth/logout"}
UUID_QUALQUER = "00000000-0000-0000-0000-000000000001"


def _rotas():
    for caminho, metodos in app.openapi()["paths"].items():
        if caminho not in PUBLICAS:
            for metodo in metodos:
                yield metodo.upper(), caminho.replace("{", "").replace("}", "")


@pytest.mark.parametrize(("metodo", "caminho"), sorted(set(_rotas())))
def test_rota_sem_token_responde_401(client, metodo, caminho):
    caminho = "/".join(UUID_QUALQUER if p.endswith("_id") else p for p in caminho.split("/"))
    assert client.request(metodo, caminho).status_code == 401


def test_varredura_encontrou_as_rotas():
    assert len(set(_rotas())) > 15


def test_toda_acao_tem_perfis_na_matriz():
    assert set(MATRIZ) == set(Acao)
    assert all(MATRIZ[acao] for acao in Acao)
