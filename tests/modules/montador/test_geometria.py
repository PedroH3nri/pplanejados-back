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
