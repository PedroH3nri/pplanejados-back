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
