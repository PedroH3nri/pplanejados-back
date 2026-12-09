"""Cifra dos segredos no banco: abre com a mesma chave e contexto, falha se adulterado."""

import base64
import os

import pytest
from pydantic import SecretStr

from app.core import cifra
from app.core.config import settings


@pytest.fixture(autouse=True)
def mestra(monkeypatch):
    """Chave mestra aleatória só para o teste."""
    chave = base64.urlsafe_b64encode(os.urandom(32)).decode()
    monkeypatch.setattr(settings, "cifra_chave", SecretStr(chave))


def test_ida_e_volta_com_nonce_novo():
    a, b = cifra.cifrar("segredo", "ctx"), cifra.cifrar("segredo", "ctx")
    assert a != b and "segredo" not in a
    assert cifra.decifrar(a, "ctx") == "segredo"


def test_contexto_ou_dado_adulterado_nao_abre():
    guardado = cifra.cifrar("segredo", "ctx")
    with pytest.raises(cifra.CifraIndisponivel):
        cifra.decifrar(guardado, "outro")
    bruto = bytearray(base64.urlsafe_b64decode(guardado))
    bruto[-1] ^= 1
    with pytest.raises(cifra.CifraIndisponivel):
        cifra.decifrar(base64.urlsafe_b64encode(bytes(bruto)).decode(), "ctx")


def test_chave_mestra_ruim_ou_ausente(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "cifra_chave", SecretStr("curta"))
    assert cifra.chave_mestra() is None
    monkeypatch.setattr(settings, "cifra_chave", None)
    arquivo = tmp_path / "cifra_chave"
    arquivo.write_text(base64.urlsafe_b64encode(os.urandom(32)).decode() + "\n")
    monkeypatch.setattr(settings, "cifra_chave_arquivo", str(arquivo))
    assert cifra.chave_mestra() is not None
    monkeypatch.setattr(settings, "cifra_chave_arquivo", None)
    with pytest.raises(cifra.CifraIndisponivel):
        cifra.cifrar("x", "ctx")
