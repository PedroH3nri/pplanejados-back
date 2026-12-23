"""Interno do guarda-roupa: contrato, peças por tipo, ferragens e custo."""

import pytest
from pydantic import TypeAdapter, ValidationError

from app.modules.montador.dtos.projeto import Elemento, Projeto
from app.modules.montador.services.custo import ferragens
from app.modules.montador.services.geometria import pecas_do_elemento

elemento = TypeAdapter(Elemento)


def roupeiro(interno, **o):
    """Caixa de 1.800 × 2.200 × 600 com duas colunas e o interno dado."""
    base = {"id": "e1", "tipo": "caixa", "L": 1800, "A": 2200, "P": 600, "e": 18, "D": 1}
    return elemento.validate_python(base | {"R": 100, "N": 2, "n": 2, "interno": interno} | o)


def grupos(el):
    """Peças do elemento por grupo."""
    out: dict[str, list] = {}
    for p in pecas_do_elemento(el):
        out.setdefault(p.g, []).append(p)
    return out


def test_contrato_recusa_tipo_desconhecido_e_mais_itens_que_colunas():
    """Só os seis tipos, até 4 gavetas e no máximo um item por coluna."""
    with pytest.raises(ValidationError):
        roupeiro([{"tipo": "cabideiro_magico"}])
    with pytest.raises(ValidationError):
        roupeiro([{"tipo": "cabideiro_gaveteiro", "gavetas": 6}])
    with pytest.raises(ValidationError, match="mais itens que colunas"):
        roupeiro([{"tipo": "prateleiras"}] * 3)


def test_cabideiro_com_gaveteiro_poe_gavetas_atras_da_porta_e_cabide_acima():
    """3 frentes 20 mm atrás da porta, calços nas laterais e 1.000 mm livres sob o tubo."""
    g = grupos(
        roupeiro([{"tipo": "cabideiro_gaveteiro", "gavetas": 3}, {"tipo": "cabideiro_longo"}])
    )
    assert len(g["gav-frente"]) == 3
    assert max(p.z1 for p in g["gav-frente"]) == 580
    assert len(g["calco"]) == 2
    tubos = sorted(g["tubo-cabide"], key=lambda p: p.x0)
    topo_gaveteiro = max(p.y1 for p in g["calco"])
    assert tubos[0].y0 - topo_gaveteiro >= 1000
    assert tubos[1].y0 - 118 >= 1500
    assert [p.gaveta for p in g["gav-frente"]] == [1, 2, 3]


def test_vao_baixo_vira_prateleiras_e_sem_interno_nada_muda():
    """Cabideiro duplo num vão de 1.200 mm fica com prateleiras; sem interno vale o N."""
    baixo = roupeiro([{"tipo": "cabideiro_duplo"}], A=1200, D=0, L=900)
    assert "tubo-cabide" not in grupos(baixo)
    assert len(grupos(roupeiro(None))["prateleira"]) == 4


def test_ferragens_do_interno():
    """Tubo cortado na medida, 2 suportes por tubo, corrediça por gaveta e pinos das prateleiras."""
    el = roupeiro([{"tipo": "cabideiro_gaveteiro", "gavetas": 2}, {"tipo": "cabideiro_longo"}])
    itens = {
        f.nome: f.qtd
        for f in ferragens(
            Projeto.model_validate({"nome": "T", "elementos": [el.model_dump(by_alias=True)]})
        )
    }
    assert itens["Suporte de tubo oval (flange)"] == 4
    assert itens["Corrediça telescópica 550 mm (par)"] == 2
    assert itens["Tubo oval cromado 30 × 15 mm, corte de 867 mm"] == 2
    assert itens["Suporte de prateleira (pino)"] == 4 * len(grupos(el)["prateleira"])
