"""Plano de corte: mesmos casos do protótipo aprovado (casos/corte.json)."""

import json
from pathlib import Path

import pytest

from app.modules.montador.dtos.calculo import ItemEstoque, PecaCorte
from app.modules.montador.services.corte import plano_corte

CASOS = json.loads((Path(__file__).parent / "casos" / "corte.json").read_text())


def _peca(p: dict) -> PecaCorte:
    """Peça do caso com os campos que o plano não usa preenchidos."""
    return PecaCorte(
        n=p["n"], id=f"p{p['n']}", el="e1", g="lateral", nome="", el_nome="", mat=p["mat"],
        esp=p["esp"], tex=p["tex"], c=p["c"], l=p["l"], girar=p["girar"], fita=0, fita_txt="",
    )  # fmt: skip


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_plano_igual_ao_prototipo(caso):
    """Mesmas chapas, mesmas posições, aproveitamento e sobras do protótipo."""
    estoque = [ItemEstoque(**s) for s in caso["estoque"]]
    plano = plano_corte([_peca(p) for p in caso["pecas"]], estoque, caso["usar_estoque"])
    saida = [g.model_dump(by_alias=True) for g in plano]
    for g in saida:
        for c in g["chapas"]:
            c["sobras"] = [list(s) for s in c["sobras"]]
            c.pop("local")
    assert saida == caso["saida"]


def test_chapa_nova_usa_a_medida_do_produto_cadastrado():
    """Sem saldo, o produto cadastrado dá a medida da chapa a comprar; sem ele, 2750 × 1850."""
    peca = _peca(
        {"n": 1, "mat": "mdf", "esp": 18, "tex": "padrao", "c": 2600, "l": 1700, "girar": True}
    )
    cadastro = [ItemEstoque(id="p1", tipo="chapa", mat="mdf", esp=18, L=2440, A=1830, qtd=0)]
    assert plano_corte([peca], [], False)[0].chapas[0].largura == 2750
    assert plano_corte([peca], [], False)[0].chapas[0].altura == 1850
    plano = plano_corte([peca], cadastro, False)[0]
    assert plano.nao_cabe == [1] and not plano.chapas
    menor = _peca(
        {"n": 2, "mat": "mdf", "esp": 18, "tex": "padrao", "c": 2000, "l": 1000, "girar": True}
    )
    chapa = plano_corte([menor], cadastro, True)[0].chapas[0]
    assert (chapa.origem, chapa.largura, chapa.altura) == ("comprar", 2440, 1830)
