"""Salvar no orçamento com versões, recalcular com preços atuais e a biblioteca de móveis."""

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.banco import Base
from app.modules.montador.dtos.orcamento import PedidoMovelSalvo, PedidoRetrato
from app.modules.montador.models.orcamento import MontadorRetrato
from app.modules.montador.services import biblioteca, orcamento
from app.modules.montador.services.catalogo import PUXADORES_PADRAO

CAIXA = {"id": "e1", "tipo": "caixa", "L": 800, "A": 700, "P": 350, "e": 18, "N": 1, "n": 2,
         "cfgPortas": [{"dob": 2}, {"dob": 2}], "puxModelo": "alca-160"}  # fmt: skip
FOTO = "data:image/png;base64,iVBORw0KGgo="


@pytest.fixture
def sessao():
    """Banco SQLite em memória com as tabelas do montador."""
    motor = create_engine("sqlite://")
    Base.metadata.create_all(motor)
    with Session(motor) as s:
        yield s


def pedido(**extra):
    """Pedido de salvar no orçamento com uma caixa de duas portas."""
    base = {"orcamento": "ORC-2026-061", "nome": "Aéreo pia", "projeto": {"nome": "Aéreo",
            "elementos": [CAIXA]}, "foto": FOTO}  # fmt: skip
    return PedidoRetrato.model_validate(base | extra)


def test_salvar_cria_item_e_editar_cria_versao_seguinte(sessao):
    """Versão 1 no item novo; salvar de novo no mesmo item vira versão 2 e a 1 fica igual."""
    v1 = orcamento.salvar_no_orcamento(sessao, "vendas", "ana", pedido(quantidade=2))
    assert (v1.item, v1.versao, v1.quantidade) == (1, 1, 2)
    assert v1.preco_total == pytest.approx(2 * v1.preco_unitario)
    assert v1.medidas == "800 × 700 × 368 mm"
    assert [g.nome for g in v1.materiais][:1] == ["Chapas"]
    maior = {**CAIXA, "L": 1200}
    v2 = orcamento.salvar_no_orcamento(
        sessao, "gerente", "ana", pedido(item=1, projeto={"nome": "Aéreo", "elementos": [maior]})
    )
    assert (v2.item, v2.versao) == (1, 2)
    assert v2.preco_unitario > v1.preco_unitario
    hist = orcamento.versoes(sessao, "ORC-2026-061", 1)
    assert [r.versao for r in hist] == [1, 2]
    assert hist[0].preco_unitario == v1.preco_unitario
    outro = orcamento.salvar_no_orcamento(sessao, "vendas", "ana", pedido(nome="Balcão"))
    assert (outro.item, outro.versao) == (2, 1)


def test_recalcular_mostra_diferenca_sem_mudar_o_retrato(sessao):
    """Preço do puxador subiu no cadastro: a diferença aparece, o retrato continua igual."""
    r = orcamento.salvar_no_orcamento(sessao, "vendas", "ana", pedido())
    mais_caro = {
        m.id: (m.model_copy(update={"preco": m.preco + 10}) if m.id == "alca-160" else m)
        for m in PUXADORES_PADRAO
    }
    d = orcamento.recalcular(sessao, "vendas", r.id, mais_caro)
    assert d.preco_congelado == r.preco_total
    assert d.diferenca > 0
    assert [(x.grupo, x.agora - x.antes) for x in d.linhas if x.grupo == "Ferragens"] == [
        ("Ferragens", pytest.approx(20))
    ]
    linha = sessao.get(MontadorRetrato, r.id)
    assert float(linha.preco_unitario) == r.preco_unitario
    assert orcamento.recalcular(sessao, "gerente", r.id).diferenca == 0


@pytest.mark.parametrize("papel", ["marceneiro", "", "admin"])
def test_so_vendas_e_gerente_salvam_no_orcamento(sessao, papel):
    """Marceneiro e papéis desconhecidos não salvam nem recalculam."""
    with pytest.raises(orcamento.SemPermissaoError):
        orcamento.salvar_no_orcamento(sessao, papel, "x", pedido())
    with pytest.raises(orcamento.SemPermissaoError):
        orcamento.recalcular(sessao, papel, 1)


@pytest.mark.parametrize(
    "campo",
    [
        {"orcamento": "ORC-61"},
        {"orcamento": "'; drop table x"},
        {"nome": "<script>"},
        {"nome": ""},
        {"quantidade": 0},
        {"ambiente": "<b>Cozinha</b>"},
        {"foto": "data:image/svg+xml;base64,PHN2Zz4="},
        {"foto": "javascript:alert(1)"},
    ],
)
def test_pedido_invalido_e_barrado(campo):
    """Código do orçamento, nome, quantidade, ambiente e foto passam por validação."""
    with pytest.raises(ValidationError):
        pedido(**campo)


def test_retrato_inexistente(sessao):
    """Recalcular um id que não existe avisa em vez de quebrar."""
    with pytest.raises(orcamento.RetratoNaoEncontradoError):
        orcamento.recalcular(sessao, "gerente", 999)


def test_biblioteca_guarda_lista_e_abre_copia(sessao):
    """Móvel salvo entra na lista com busca e abre como projeto válido."""
    projeto = {"nome": "Aéreo", "elementos": [CAIXA]}
    pd = PedidoMovelSalvo.model_validate(
        {"nome": "Armário aéreo pia", "orcamento": "ORC-2026-054", "projeto": projeto}
    )
    salvo = biblioteca.salvar_movel(sessao, "marceneiro", "bia", pd)
    assert (salvo.nome, salvo.elementos) == ("Armário aéreo pia", 1)
    assert [m.id for m in biblioteca.listar_moveis(sessao, "vendas", "054")[0]] == [salvo.id]
    assert biblioteca.listar_moveis(sessao, "vendas", "guarda-roupa") == ([], 0)
    aberto = biblioteca.abrir_movel(sessao, "gerente", salvo.id)
    assert aberto.elementos[0].largura == 800
    assert biblioteca.abrir_movel(sessao, "gerente", 999) is None
    with pytest.raises(biblioteca.SemPermissaoError):
        biblioteca.listar_moveis(sessao, "cliente")


def test_medidas_pelas_pecas_sem_puxador_e_sem_nan():
    """Lateral mede a espessura na largura; porta entra; puxador e geladeira não."""
    lat = {"tipo": "painel", "orient": "lateral", "y": 0, "z": 0,
           "L": 600, "A": 820, "P": 560, "e": 18}  # fmt: skip
    porta = {"id": "e3", "tipo": "porta", "x": 2, "y": 102, "z": 560, "L": 796, "A": 716,
             "e": 18, "n": 1, "R": 0, "puxModelo": "alca-160"}  # fmt: skip
    geladeira = {"id": "e4", "tipo": "aparelho", "ap": "geladeira", "x": 900,
                 "L": 700, "A": 1800, "P": 700}  # fmt: skip
    elementos = [{**lat, "id": "e1", "x": 0}, {**lat, "id": "e2", "x": 782}, porta, geladeira]
    projeto = pedido(projeto={"nome": "B", "elementos": elementos}).projeto
    assert orcamento.medidas_totais(projeto) == "800 × 820 × 578 mm"
    assert biblioteca.medidas(projeto) == "800 × 820 × 578"
