import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.modules.registro_modelos  # noqa: F401
from app.core.banco import Base, obter_sessao
from app.core.config import settings
from app.core.security import gerar_hash_senha
from app.main import app
from app.modules.usuarios.models import Perfil, Usuario
from app.modules.usuarios.services.limite_tentativas import limite_login

SENHA = "senha-forte-123"
DOMINIO = "realplanejados.com.br"


@pytest.fixture(autouse=True)
def arquivos_temporarios(tmp_path, monkeypatch):
    """Fotos e arquivos dos testes vão para uma pasta temporária."""
    monkeypatch.setattr(settings, "arquivos_dir", str(tmp_path / "arquivos"))


@pytest.fixture
def sessao():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(engine, expire_on_commit=False)

    def _sessao_teste():
        with fabrica() as s:
            yield s

    app.dependency_overrides[obter_sessao] = _sessao_teste
    with fabrica() as s:
        yield s
    app.dependency_overrides.clear()
    limite_login._falhas.clear()


@pytest.fixture
def client(sessao):
    return TestClient(app)


@pytest.fixture
def usuarios(sessao):
    criados = {}
    for perfil, nome in [
        (Perfil.GERENTE, "Marcos Gerente"),
        (Perfil.MARCENEIRO, "Ivo Marceneiro"),
        (Perfil.VENDAS, "Juliana Rocha"),
    ]:
        u = Usuario(
            nome=nome,
            email=f"{perfil.value}@{DOMINIO}",
            perfil=perfil,
            senha_hash=gerar_hash_senha(SENHA),
        )
        sessao.add(u)
        criados[perfil.value] = u
    outro = Usuario(
        nome="Outro Vendedor",
        email=f"outro@{DOMINIO}",
        perfil=Perfil.VENDAS,
        senha_hash=gerar_hash_senha(SENHA),
    )
    sessao.add(outro)
    criados["outro_vendedor"] = outro
    sessao.commit()
    return criados


def entrar(client, email, senha=SENHA):
    r = client.post("/auth/login", json={"email": email, "senha": senha})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client, usuarios):
    def _auth(chave):
        return entrar(client, usuarios[chave].email)

    return _auth
