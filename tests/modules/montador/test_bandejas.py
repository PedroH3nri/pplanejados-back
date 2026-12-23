"""Prateleiras deslizantes: bandeja, calço e corrediça no corte, no custo e na produção."""

import pytest
from pydantic import ValidationError

from app.modules.montador.dtos.calculo import PedidoCalculo
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services.calculo import calcular
from app.modules.montador.services.geometria import pecas_do_elemento
from app.modules.montador.services.producao import producao


def projeto(**o):
    """Projeto com 3 prateleiras deslizantes num vão de 564 × 700 × 520."""
    base = {"id": "e1", "tipo": "gavetas", "interna": True, "bandeja": True, "G": 3}
    base |= {"L": 564, "A": 700, "P": 520, "puxModelo": "toque"}
    base |= {"fx0": 20, "fx1": 544, "fy0": 0, "fy1": 700}
    return Projeto.model_validate({"nome": "Teste", "elementos": [base | o]})


@pytest.mark.parametrize(
    "o", [{"interna": False}, {"trilho": "oculto"}, {"L": 180}, {"P": 240}, {"G": 6}]
)
def test_vao_pequeno_ou_configuracao_invalida_e_recusado(o):
    """Sem porta na frente, sem espaço ou com trilho oculto a prateleira deslizante não entra."""
    with pytest.raises(ValidationError):
        projeto(**o)


def test_bandeja_cabe_no_vao_e_nao_sobe_na_de_cima():
    """As peças ficam dentro do vão, a frente é baixa e cada bandeja fica no próprio nível."""
    pecas = pecas_do_elemento(projeto().elementos[0])
    assert min(p.x0 for p in pecas) == 0 and max(p.x1 for p in pecas) == 564
    assert max(p.y1 for p in pecas) <= 700
    frentes = [p for p in pecas if p.g == "gav-frente"]
    assert [round(p.y1 - p.y0, 3) for p in frentes] == [90, 90, 90]
    assert all(b.y0 - a.y1 >= 30 for a, b in zip(frentes, frentes[1:], strict=False))


def test_corredicas_no_custo_sem_puxador():
    """Um par de corrediças por prateleira, com o parafuso do calço e sem puxador."""
    p = projeto()
    c = calcular(PedidoCalculo(projeto=p))
    qtd = {f.nome: f.qtd for f in c.ferragens}
    assert qtd["Corrediça telescópica 500 mm (par)"] == 3
    assert qtd["Parafuso 3,5 × 30 (calço da corrediça)"] == 12
    assert not any("uxador" in ln.nome for ln in c.linhas)
    assert {x.el_nome for x in c.pecas} == {"Prateleiras deslizantes"}
    passo = producao(p, c).montagem[0]
    assert "calços" in passo.dica


@pytest.mark.parametrize("bandeja", [True, False])
def test_gaveta_de_dentro_passa_da_dobradica(bandeja):
    """Nada que sai fica a menos de 26 mm da lateral, e o calço termina antes da dobradiça."""
    pecas = pecas_do_elemento(projeto(bandeja=bandeja).elementos[0])
    saem = [p for p in pecas if p.g in ("frente", "gav-frente", "gav-lateral")]
    assert saem and min(p.x0 for p in saem) >= 26 and max(p.x1 for p in saem) <= 564 - 26
    calcos = [p for p in pecas if p.g == "calco"]
    assert calcos and max(p.z1 for p in calcos) <= 520 + 38 - 62
