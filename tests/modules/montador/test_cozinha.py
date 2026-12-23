import json
from pathlib import Path

import pytest

from app.modules.montador.dtos.cozinha import LinhaCozinha
from app.modules.montador.dtos.projeto import Ambiente, Projeto
from app.modules.montador.services.conexoes import conferir
from app.modules.montador.services.cozinha import dob_recomendadas, gerar_linha

CASOS = json.loads((Path(__file__).parent / "casos" / "linhas.json").read_text())


def _ambiente(caso):
    return Ambiente.model_validate({k: v for k, v in caso["amb"].items() if k != "alt"})


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_linha_igual_ao_prototipo(caso):
    projeto = gerar_linha(LinhaCozinha.model_validate(caso["linha"]), _ambiente(caso))
    saida = Projeto.model_validate({"nome": "Cozinha", "amb": _ambiente(caso), **caso["saida"]})
    assert projeto.elementos == saida.elementos
    assert projeto.moveis == saida.moveis
    assert projeto.ov == saida.ov


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_linha_sem_colisao(caso):
    projeto = gerar_linha(LinhaCozinha.model_validate(caso["linha"]), _ambiente(caso))
    assert not [c for c in conferir(projeto).conexoes if c.tipo == "erro"]


@pytest.mark.parametrize(
    ("altura", "dobradicas"), [(700, 2), (900, 2), (901, 3), (1600, 3), (2200, 4), (2400, 5)]
)
def test_dobradicas_pela_altura(altura, dobradicas):
    assert dob_recomendadas(altura) == dobradicas


def test_linha_vazia_e_recusada():
    with pytest.raises(ValueError):
        LinhaCozinha.model_validate({"mods": []})
