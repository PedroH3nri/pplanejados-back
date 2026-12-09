"""Chave e modelo da IA nos Ajustes: só gerente, chave cifrada, app antes do servidor."""

import base64
import os
from types import SimpleNamespace

import httpx
import pytest
from anthropic import APIConnectionError, AuthenticationError
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import settings
from app.modules.auditoria.models import RegistroAuditoria
from app.modules.empresa.models import ConfiguracaoIa
from app.modules.empresa.services import ia_service
from tests.modules.montador.test_geracao_ia import PEDIDO, PLANO, ClienteFalso

URL = "/empresa/ia"
CHAVE = "sk-ant-api03-" + "a" * 40 + "Q7xz"
OUTRA = "sk-ant-api03-" + "b" * 40 + "Zz99"
PEDIDO_HTTP = httpx.Request("GET", "https://api.anthropic.com/v1/models")


def _mestra() -> SecretStr:
    """Chave mestra nova em base64."""
    return SecretStr(base64.urlsafe_b64encode(os.urandom(32)).decode())


class AnthropicFalsa(ClienteFalso):
    """Cliente falso que também lista modelos e guarda a chave com que foi criado."""

    def __init__(self, chave, recusar=False, fora=False):
        """Guarda a chave e o comportamento combinado."""
        super().__init__(plano=PLANO)
        self.chave, self.recusar, self.fora, self.models = chave, recusar, fora, self

    def list(self, **_):
        """Imita models.list."""
        if self.recusar:
            resposta = httpx.Response(401, request=PEDIDO_HTTP)
            raise AuthenticationError("invalid x-api-key", response=resposta, body=None)
        if self.fora:
            raise APIConnectionError(request=PEDIDO_HTTP)
        return SimpleNamespace(data=[SimpleNamespace(id="claude-opus-5-5", display_name="Opus")])


@pytest.fixture
def anthropic(monkeypatch):
    """Troca o cliente da Anthropic por um falso; devolve a lista de clientes criados."""
    criados, modo = [], {}
    monkeypatch.setattr(settings, "cifra_chave", _mestra())
    monkeypatch.setattr(settings, "ia_chave", None)
    monkeypatch.setattr(settings, "ia_chave_arquivo", None)

    def _criar(chave):
        criados.append(AnthropicFalsa(chave, **modo))
        return criados[-1]

    monkeypatch.setattr(ia_service, "cliente_anthropic", _criar)
    return SimpleNamespace(criados=criados, modo=modo)


def test_so_gerente(client, auth, anthropic):
    assert client.get(URL).status_code == 401
    for perfil in ("vendas", "marceneiro"):
        h = auth(perfil)
        assert client.get(URL, headers=h).status_code == 403
        assert client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=h).status_code == 403
        assert client.delete(f"{URL}/chave", headers=h).status_code == 403
        assert client.put(URL, json={"limite_dia": 5}, headers=h).status_code == 403
        assert client.get(f"{URL}/modelos", headers=h).status_code == 403


def test_chave_cifrada_nunca_volta(client, auth, anthropic, sessao):
    h = auth("gerente")
    r = client.put(f"{URL}/chave", json={"chave": f"  {CHAVE} "}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["origem"] == "app" and r.json()["final"] == "Q7xz"
    assert r.json()["cadastrada_por"]
    assert anthropic.criados[-1].chave == CHAVE
    for resposta in (r, client.get(URL, headers=h)):
        assert CHAVE not in resposta.text and "a" * 40 not in resposta.text
    guardada = sessao.scalar(select(ConfiguracaoIa))
    assert guardada.chave_cifrada and CHAVE not in guardada.chave_cifrada
    auditoria = sessao.scalars(select(RegistroAuditoria)).all()
    assert auditoria and all(CHAVE not in str(a.depois) for a in auditoria)


def test_chave_recusada_ou_anthropic_fora_nada_salvo(client, auth, anthropic):
    h = auth("gerente")
    anthropic.modo["recusar"] = True
    r = client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=h)
    assert r.status_code == 400 and "recusou" in r.json()["detail"]
    anthropic.modo.clear()
    anthropic.modo["fora"] = True
    assert client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=h).status_code == 503
    assert client.get(URL, headers=h).json()["origem"] == "nenhuma"


def test_sem_chave_mestra_nao_cadastra(client, auth, anthropic, monkeypatch):
    monkeypatch.setattr(settings, "cifra_chave", None)
    monkeypatch.setattr(settings, "cifra_chave_arquivo", None)
    h = auth("gerente")
    assert client.get(URL, headers=h).json()["cifra_pronta"] is False
    assert client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=h).status_code == 503
    assert anthropic.criados == []


def test_app_antes_do_servidor_e_remover(client, auth, anthropic, monkeypatch):
    h = auth("gerente")
    monkeypatch.setattr(settings, "ia_chave", SecretStr(OUTRA))
    assert client.get(URL, headers=h).json()["origem"] == "servidor"
    client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=h)
    assert client.get(URL, headers=h).json()["origem"] == "app"
    r = client.delete(f"{URL}/chave", headers=h)
    assert r.json()["origem"] == "servidor" and r.json()["final"] == "Zz99"
    monkeypatch.setattr(settings, "ia_chave", None)
    assert client.get(URL, headers=h).json()["origem"] == "nenhuma"


def test_chave_mestra_trocada_volta_para_o_servidor(client, auth, anthropic, monkeypatch):
    h = auth("gerente")
    client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=h)
    monkeypatch.setattr(settings, "cifra_chave", _mestra())
    corpo = client.get(URL, headers=h).json()
    assert corpo["origem"] == "nenhuma" and corpo["chave_ilegivel"] is True


def test_geracao_usa_chave_modelo_e_limite_dos_ajustes(client, auth, anthropic):
    g = auth("gerente")
    client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=g)
    r = client.put(URL, json={"modelo": "claude-opus-5-5", "limite_dia": 1}, headers=g)
    assert r.json()["modelo"] == "claude-opus-5-5" and r.json()["limite_dia"] == 1
    v = auth("vendas")
    gerado = client.post("/montador/ambientes/gerar-ia/arranjo", json=PEDIDO, headers=v)
    assert gerado.status_code == 200, gerado.text
    assert gerado.json()["modelo"] == "claude-opus-5-5"
    cliente = anthropic.criados[-1]
    assert cliente.chave == CHAVE and cliente.chamadas[0]["model"] == "claude-opus-5-5"
    arranjo = "/montador/ambientes/gerar-ia/arranjo"
    assert client.post(arranjo, json=PEDIDO, headers=v).status_code == 429
    assert client.get(URL, headers=g).json()["usadas_hoje"] == 1
    padrao = client.put(URL, json={"modelo": None, "limite_dia": None}, headers=g).json()
    assert padrao["modelo"] is None and padrao["modelo_padrao"] == settings.ia_modelo


def test_modelos_da_conta(client, auth, anthropic):
    h = auth("gerente")
    conhecidos = client.get(f"{URL}/modelos", headers=h).json()
    assert {"id": "claude-sonnet-5-5", "nome": "Claude Sonnet 5.5"} in conhecidos
    client.put(f"{URL}/chave", json={"chave": CHAVE}, headers=h)
    assert client.get(f"{URL}/modelos", headers=h).json() == [
        {"id": "claude-opus-5-5", "nome": "Opus"}
    ]


@pytest.mark.parametrize(
    ("rota", "corpo"),
    [
        ("/chave", {"chave": "abc"}),
        ("/chave", {"chave": "sk-ant-<script>alert(1)</script>xxxxxxxxxxxx"}),
        ("/chave", {"chave": CHAVE, "extra": 1}),
        ("", {"modelo": "gpt-4"}),
        ("", {"limite_dia": 0}),
        ("", {"limite_dia": 501}),
    ],
)
def test_entradas_invalidas(client, auth, anthropic, rota, corpo):
    assert client.put(f"{URL}{rota}", json=corpo, headers=auth("gerente")).status_code == 422
