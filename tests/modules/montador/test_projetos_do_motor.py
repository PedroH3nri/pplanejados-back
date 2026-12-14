"""Projetos do motor dos cômodos (rodadas aprovadas): o contrato aceita e o cálculo fecha."""

import json
from pathlib import Path

import pytest

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.projeto import Gaveteiro, Painel, Projeto
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.geometria import pecas_do_elemento

CASOS = json.loads((Path(__file__).parent / "casos" / "projetos_do_motor.json").read_text())


@pytest.mark.parametrize("bruto", CASOS, ids=[c["nome"] for c in CASOS])
def test_projeto_do_motor_valida_e_calcula(bruto):
    """Cada cômodo das rodadas passa no contrato e gera lista de corte e custo."""
    projeto = Projeto.model_validate(bruto)
    resultado = calcular(PedidoCalculo(projeto=projeto, usarEstoque=False))
    assert resultado.linhas


def painel(**o):
    """Tampo deitado de 1.000 × 600 em MDF 18."""
    base = {"id": "e1", "tipo": "painel", "orient": "horizontal", "L": 1000, "A": 18, "P": 600}
    return Painel.model_validate(base | {"e": 18} | o)


def test_chapa_em_l_ocupa_o_retangulo_envolvente():
    """A chapa em L conta pelo retângulo que a envolve (perna até a profundidade p)."""
    (peca,) = pecas_do_elemento(painel(formaL={"lado": "fim", "w": 580, "p": 1082}))
    assert (peca.x1, peca.z1) == (1000, 1082)


def test_cuba_do_banheiro_recorta_sem_corpo_inox():
    """A cuba de louça do banheiro é só o recorte; a medida pode vir da cuba escolhida."""
    pecas = pecas_do_elemento(painel(mat="pedra", pedra="branco-dallas", cuba="banho", cubaW=460))
    assert not [p for p in pecas if p.g == "cuba"]


def test_caixa_da_pia_com_travessas_no_lugar_do_tampo():
    """Caixa da pia leva duas travessas de 100 mm em vez do tampo inteiro."""
    caixa = {"id": "e1", "tipo": "caixa", "L": 800, "A": 700, "P": 550, "e": 18, "n": 0}
    pecas = pecas_do_elemento(
        Projeto.model_validate({"nome": "t", "elementos": [caixa | {"travessas": True}]}).elementos[
            0
        ]
    )
    tampos = [p for p in pecas if p.g == "basetampo" and p.y1 == 700]
    assert [(p.z0, p.z1) for p in tampos] == [(0, 100), (450, 550)]


def test_gaveta_de_cima_em_u_para_o_sifao():
    """No gabinete com sifão a gaveta de cima ganha o recorte em U atrás."""
    base = {"id": "e1", "tipo": "gaveteiro", "L": 800, "A": 500, "P": 450, "e": 18, "G": 2}
    com = pecas_do_elemento(Gaveteiro.model_validate(base | {"sifao": True}))
    sem = pecas_do_elemento(Gaveteiro.model_validate(base))
    assert len([p for p in com if p.gaveta == 2]) > len([p for p in sem if p.gaveta == 2])


def test_folha_de_correr_de_vidro():
    """A folha marcada como vidro sai de vidro no guarda-roupa de correr."""
    caixa = {"id": "e1", "tipo": "caixa", "L": 1800, "A": 2400, "P": 600, "e": 18, "n": 3}
    el = Projeto.model_validate(
        {
            "nome": "t",
            "elementos": [caixa | {"abertura": "correr", "folhasCorrer": ["mdf", "vidro", "mdf"]}],
        }
    ).elementos[0]
    folhas = [p.folha for p in pecas_do_elemento(el) if p.g == "porta"]
    assert folhas == ["", "vidro", ""]


def test_projeto_guarda_as_cores_fixas_do_estilo():
    """Cores por grupo de peça (tapete, tecido, palhinha) vão com o projeto; fora do hex, recusa."""
    base = {"nome": "Quarto", "elementos": []}
    p = Projeto.model_validate(
        base | {"cores": {"ap-tapete": "#b3a791", "miolo-palhinha": "#d9d2c3"}}
    )
    assert p.cores["ap-tapete"] == "#b3a791"
    with pytest.raises(ValueError):
        Projeto.model_validate(base | {"cores": {"ap-tapete": "red"}})
    with pytest.raises(ValueError):
        Projeto.model_validate(base | {"cores": {"Tapete/x": "#000000"}})
