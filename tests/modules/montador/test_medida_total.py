"""Medida total: com medidaTotal, o P da caixa, do gaveteiro e do nicho é o do móvel inteiro."""

import pytest

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.geometria import pecas_no_ambiente
from app.modules.montador.services.orcamento import FORA_DA_MEDIDA

ANTIGOS = [
    {"tipo": "caixa", "L": 800, "A": 720, "P": 560, "e": 18, "N": 1, "n": 2, "R": 100},
    {"tipo": "caixa", "L": 1600, "A": 2400, "P": 600, "e": 18, "D": 1, "N": 2, "n": 2,
     "R": 100, "abertura": "correr"},
    {"tipo": "gaveteiro", "L": 500, "A": 820, "P": 540, "e": 18, "R": 100, "G": 4},
    {"tipo": "nicho", "L": 600, "A": 300, "P": 250, "e": 18, "y": 1300},
]  # fmt: skip
FRENTE = [18, 50, 18, 0]


def projeto(el: dict) -> Projeto:
    """Projeto de teste com um elemento só."""
    return Projeto.model_validate({"nome": "Teste", "elementos": [{"id": "e1", **el}], "ov": {}})


def total(el: dict, frente: float) -> dict:
    """O mesmo elemento convertido para a medida total, como o front faz ao abrir."""
    return el | {"P": el["P"] + frente, "medidaTotal": True}


@pytest.mark.parametrize(("el", "frente"), zip(ANTIGOS, FRENTE, strict=True))
def test_converter_nao_muda_pecas_nem_custo(el, frente):
    """Antigo (P do corpo) e convertido (P total) dão as mesmas peças e o mesmo preço."""
    antigo, novo = projeto(el), projeto(total(el, frente))
    assert pecas_no_ambiente(novo.elementos[0]) == pecas_no_ambiente(antigo.elementos[0])
    a = calcular(PedidoCalculo(projeto=antigo, usarEstoque=False))
    b = calcular(PedidoCalculo(projeto=novo, usarEstoque=False))
    assert b.preco == a.preco
    assert [ln.nome for ln in b.linhas] == [ln.nome for ln in a.linhas]


def test_caixa_de_580_ocupa_580():
    """Caixa com 2 portas e P total de 580: do fundo à frente das portas dá 580 (sem puxador)."""
    el = projeto({**ANTIGOS[0], "P": 580, "medidaTotal": True}).elementos[0]
    pecas = [p for p in pecas_no_ambiente(el) if p.g not in FORA_DA_MEDIDA]
    assert max(p.z1 for p in pecas) - min(p.z0 for p in pecas) == 580
