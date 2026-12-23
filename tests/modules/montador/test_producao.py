"""Ordem de produção, etiquetas, pedido da marmoraria e plano de montagem."""

import json
from pathlib import Path

import pytest

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.exemplos import exemplos
from app.modules.montador.services.producao import fmt, producao

PASTA = Path(__file__).parent / "casos"
CASOS = json.loads((PASTA / "producao.json").read_text())
ESTOQUE = json.loads((PASTA / "calculo.json").read_text())["estoque"]


def gerar(projeto, estoque=(), **amb):
    """Calcula e gera a produção do projeto (dicionário ou Projeto)."""
    p = projeto if isinstance(projeto, Projeto) else Projeto.model_validate(projeto)
    pedido = PedidoCalculo(projeto=p, estoque=list(estoque))
    return producao(pedido.projeto, calcular(pedido))


def projeto(*elementos, amb=None):
    """Projeto de teste com os elementos dados."""
    return {"nome": "Teste", "elementos": list(elementos), **({"amb": amb} if amb else {})}


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_producao_igual_ao_caso_compartilhado(caso):
    """A mesma produção no back e no front (o front confere o mesmo arquivo)."""
    p = (
        exemplos()[caso["exemplo"]]
        if "exemplo" in caso
        else Projeto.model_validate(caso["projeto"])
    )
    pedido = PedidoCalculo(projeto=p, estoque=ESTOQUE, parametros=caso["parametros"])
    saida = json.loads(json.dumps(producao(pedido.projeto, calcular(pedido)).model_dump()))
    assert saida == caso["saida"]


def test_fmt_como_no_navegador():
    """Milhar com ponto, decimal com vírgula e arredondamento para cima no meio."""
    assert fmt(1234.5) == "1.235"
    assert fmt(55.95, 1) == "56,0"
    assert fmt(2750) == "2.750"


def test_etiqueta_da_porta_com_caneco_e_pistao():
    """Porta basculante: furos de caneco e base do pistão; lateral com calço."""
    caixa = {"id": "e1", "tipo": "caixa", "L": 600, "A": 400, "P": 350, "e": 18, "n": 1,
             "cfgPortas": [{"lado": "cima", "dob": 2}], "frente": "shaker"}  # fmt: skip
    r = gerar(projeto(caixa))
    por_id = {e.id: e for e in r.etiquetas}
    assert por_id["porta-1"].usinagem.startswith("2 furos de caneco 35 mm · base do pistão")
    assert "moldura shaker 65 mm" in por_id["porta-1"].usinagem
    assert por_id["porta-1"].fita == "sem fita (pintada)" and por_id["porta-1"].lados_fita == []
    assert "calços das dobradiças" in por_id["lateral-1"].usinagem
    assert [e.cod for e in r.etiquetas][:3] == ["P01", "P02", "P03"]
    portas = next(p for p in r.montagem if p.k == "portas")
    assert portas.ferragens == ["2 × dobradiça de caneco 35 mm", "2 × pistão a gás"]


def test_etapas_com_estoque_e_compra():
    """Separar material diz de onde vêm as chapas; as horas somam as etapas."""
    caixa = {"id": "e1", "tipo": "caixa", "L": 800, "A": 700, "P": 500, "e": 18, "N": 1}
    r = gerar(projeto(caixa), ESTOQUE)
    assert r.etapas[0].info.startswith("Do estoque: ")
    assert r.horas == pytest.approx(sum(e.horas for e in r.etapas))
    assert gerar(projeto(caixa)).etapas[0].info == "Comprar 2 chapas."


def test_pedido_da_marmoraria_com_ponta_na_parede():
    """Tampo encostado na parede da esquerda: ponta sem acabamento e recortes com centro."""
    tampo = {"id": "e1", "tipo": "painel", "x": 0, "L": 1800, "A": 600, "P": 600, "e": 20,
             "orient": "horizontal", "mat": "pedra", "pedra": "sao-gabriel", "cuba": "simples",
             "cubaX": 500}  # fmt: skip
    r = gerar(projeto(tampo, amb={"L": 3000, "P": 2200, "A": 2700}))
    (pd,) = r.marmoraria
    assert pd.ponta_esquerda_na_parede and not pd.ponta_direita_na_parede
    assert pd.notas[1].startswith("Ponta esquerda encostada na parede")
    assert ("Recorte cuba", "470 × 370 mm, centro a 500 mm da esquerda e 310 mm da parede; "
            "cuba sob a pedra, colada") in pd.linhas  # fmt: skip
    assert r.montagem == []


def test_montagem_pula_aparelho_e_pedra():
    """Eletrodoméstico e tampo de pedra não entram no plano de montagem."""
    r = gerar(exemplos()["referencia"])
    els = {p.el for p in r.montagem}
    assert "e6" not in els and "e12" not in els
    assert r.montagem[0].titulo == "Montar a estrutura"


NO_CANAL = "entra no canal das laterais"


@pytest.mark.parametrize(
    ("fundo", "lateral", "base"),
    [
        ("hdf3", "canal da base de 3 × 8 mm a 10 mm da borda de baixo", NO_CANAL),
        ("mdf6", "canal da base de 6 × 8 mm a 10 mm da borda de baixo", NO_CANAL),
        ("mdf15", "base da gaveta parafusada entre as laterais", "parafusada entre as laterais"),
    ],
)
def test_canal_da_base_da_gaveta_na_etiqueta(fundo, lateral, base):
    """Laterais e traseiras da gaveta levam o canal da base pela espessura escolhida."""
    gav = {"id": "g1", "tipo": "gaveteiro", "L": 600, "A": 880, "P": 560, "e": 18, "G": 3,
           "fundoGav": fundo}  # fmt: skip
    r = gerar(projeto(gav))
    usin = {e.id: e.usinagem for e in r.etiquetas}
    assert usin["gav-lateral-1"] == lateral and usin["gav-traseira-2"] == lateral
    assert usin["gav-fundo-1"] == base


def test_canal_da_gaveta_com_as_medidas_da_gaveta():
    """A etiqueta segue o canal configurado na gaveta."""
    gav = {"id": "g1", "tipo": "gaveteiro", "L": 600, "A": 880, "P": 560, "e": 18, "G": 2,
           "canalProf": 6, "canalAlt": 12}  # fmt: skip
    usin = {e.id: e.usinagem for e in gerar(projeto(gav)).etiquetas}
    assert usin["gav-lateral-1"] == "canal da base de 6 × 6 mm a 12 mm da borda de baixo"
