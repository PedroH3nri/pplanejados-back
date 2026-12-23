import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from app.modules.montador.dtos.projeto import Elemento
from app.modules.montador.services.geometria import pecas_giradas, pecas_no_ambiente

CASOS = json.loads((Path(__file__).parent / "casos" / "geometria.json").read_text())["casos"]
elemento = TypeAdapter(Elemento)


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_geometria_igual_ao_prototipo(caso):
    pecas = pecas_giradas(elemento.validate_python(caso["elemento"]))
    assert [p.id for p in pecas] == [c["id"] for c in caso["caixas"]]
    for p, c in zip(pecas, caso["caixas"], strict=True):
        assert p.g == c["g"]
        for k in ("x0", "x1", "y0", "y1", "z0", "z1"):
            assert getattr(p, k) == pytest.approx(c[k], abs=0.01), (p.id, k)


def test_pecas_no_ambiente_somam_a_posicao():
    el = elemento.validate_python(
        {
            "id": "e1",
            "tipo": "painel",
            "orient": "horizontal",
            "L": 800,
            "A": 18,
            "P": 550,
            "e": 18,
            "x": 100,
            "y": 850,
            "z": 10,
        }
    )
    (p,) = pecas_no_ambiente(el)
    assert (p.x0, p.x1, p.y0, p.y1, p.z0, p.z1) == (100, 900, 850, 868, 10, 560)


@pytest.mark.parametrize(
    ("fundo", "esp", "mat"), [("hdf3", 3, "hdf"), ("mdf6", 6, "mdf"), ("mdf15", 15, "mdf")]
)
def test_fundo_da_gaveta_pelo_peso(fundo, esp, mat):
    """(Pedro, 19/12) fundo no canal de 8 mm (3 e 6 mm) ou entre as laterais, parafusado (15 mm)."""
    from app.modules.montador.dtos.projeto import Projeto
    from app.modules.montador.services.corte import lista_de_corte

    base = {
        "id": "g1",
        "tipo": "gaveteiro",
        "L": 600,
        "A": 800,
        "P": 560,
        "e": 18,
        "R": 100,
        "G": 2,
    }
    base["fundo"] = False
    el = elemento.validate_python(base | {"fundoGav": fundo})
    pecas = pecas_giradas(el)
    fundos = [p for p in pecas if p.g == "gav-fundo"]
    lat = next(p for p in pecas if p.g == "gav-lateral")
    assert len(fundos) == 2
    f = fundos[0]
    assert f.y1 - f.y0 == esp
    canal = 8 if esp < 15 else 0
    assert f.y0 == lat.y0 + (10 if canal else 0)
    assert f.x0 == pytest.approx(lat.x1 - canal)
    pj = Projeto.model_validate({"nome": "t", "elementos": [base | {"fundoGav": fundo}]})
    corte = [p for p in lista_de_corte(pj) if p.nome.startswith("Fundo")]
    assert {(p.esp, p.mat) for p in corte} == {(esp, mat)}


def test_canal_da_gaveta_configuravel():
    """Fundo e altura do canal vêm da gaveta; fora da faixa (4 a 10, 5 a 30 mm) é recusado."""
    base = {"id": "g1", "tipo": "gaveteiro", "L": 600, "A": 800, "P": 560, "e": 18, "R": 100}
    el = elemento.validate_python(
        base | {"G": 1, "fundoGav": "hdf3", "canalProf": 6, "canalAlt": 14}
    )
    pecas = pecas_giradas(el)
    f = next(p for p in pecas if p.g == "gav-fundo")
    lat = next(p for p in pecas if p.g == "gav-lateral")
    assert f.x0 == lat.x1 - 6 and f.y0 == lat.y0 + 14 and f.y1 - f.y0 == 3
    with pytest.raises(ValueError):
        elemento.validate_python(base | {"G": 1, "canalProf": 12})
    with pytest.raises(ValueError):
        elemento.validate_python(base | {"G": 1, "canalAlt": 2})


@pytest.mark.parametrize(("extra", "pe"), [({}, 100), ({"y": 1500}, 0), ({"pendurado": True}, 0)])
def test_metalon_na_parede_nao_tem_pes(extra, pe):
    """A estrutura no chão fica sobre pés de 100; presa na parede, começa na prateleira de baixo."""
    base = {"id": "e1", "tipo": "metalon", "x": 0, "y": 0, "z": 0, "L": 900, "A": 640, "P": 200}
    el = TypeAdapter(Elemento).validate_python({**base, "e": 18, "N": 1, **extra})
    pecas = pecas_no_ambiente(el)
    travessa = min(p.y0 for p in pecas if p.g == "travessa-fr")
    assert travessa - min(p.y0 for p in pecas if p.g == "montante") == pe


def _centros_das_dobradicas(alturas):
    """Altura do centro de cada dobradiça de uma porta de 720 com as alturas pedidas."""
    porta = {"id": "e1", "tipo": "porta", "L": 400, "A": 720}
    porta |= {"cfgPortas": [{"dob": 2, "alturasDob": alturas}]}
    pecas = pecas_giradas(elemento.validate_python(porta))
    return [(p.y0 + p.y1) / 2 for p in pecas if p.g == "dobradica"]


def test_dobradica_fica_na_altura_escolhida():
    """A altura escolhida (da base da porta) vale; lista de outro tamanho volta ao padrão."""
    assert _centros_das_dobradicas([160, 600]) == [160, 600]
    assert _centros_das_dobradicas([160]) == _centros_das_dobradicas(None) == [100, 620]
