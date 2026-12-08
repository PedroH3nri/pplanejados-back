import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.banco import Base
from app.modules.montador.dtos.catalogo import ModeloPuxador
from app.modules.montador.services import cadastros
from app.modules.montador.services.catalogo import PUXADORES_PADRAO, TEXTURAS_PADRAO
from app.modules.montador.services.permissoes import pode


@pytest.fixture
def sessao():
    """Banco SQLite em memória com as tabelas do montador e o catálogo inicial."""
    motor = create_engine("sqlite://")
    Base.metadata.create_all(motor)
    with Session(motor) as s:
        cadastros.semear(s)
        s.commit()
        yield s


def test_semente_grava_o_catalogo_do_prototipo(sessao):
    """Os 9 modelos de puxador e as texturas do protótipo entram no banco."""
    assert {m.id for m in cadastros.listar_puxadores(sessao)} == {m.id for m in PUXADORES_PADRAO}
    assert len(cadastros.listar_texturas(sessao)) == len(TEXTURAS_PADRAO)
    alca = next(m for m in cadastros.listar_puxadores(sessao) if m.id == "alca-160")
    assert (alca.comprimento, alca.entre_furos, alca.preco) == (184, 160, 18.9)


@pytest.mark.parametrize("papel", ["gerente", "marceneiro"])
def test_gerente_e_marceneiro_cadastram_puxador(sessao, papel):
    """Novo modelo de puxador cadastrado sem mexer em código."""
    novo = ModeloPuxador(id="rasgo-30", nome="Rasgo 30", forma="recorte", H=30, inteiro=True)
    cadastros.salvar_puxador(sessao, papel, novo)
    assert "rasgo-30" in {m.id for m in cadastros.listar_puxadores(sessao)}


@pytest.mark.parametrize("papel", ["vendas", "", "admin"])
def test_outros_papeis_nao_alteram_cadastros(sessao, papel):
    """Vendas e papéis desconhecidos só leem."""
    with pytest.raises(cadastros.SemPermissaoError):
        cadastros.salvar_puxador(sessao, papel, PUXADORES_PADRAO[0])
    with pytest.raises(cadastros.SemPermissaoError):
        cadastros.salvar_textura(sessao, papel, TEXTURAS_PADRAO[0])


def test_matriz_de_permissoes():
    """Custos só o gerente edita; vendas usa o montador mas não vê custo."""
    assert pode("vendas", "usar_montador") and not pode("vendas", "ver_custos")
    assert pode("gerente", "editar_custos") and not pode("marceneiro", "editar_custos")
