"""Skills da IA: um arquivo por tipo de cômodo e pelos estilos padrão."""

from typing import get_args

from app.modules.montador.dtos.projeto import TipoComodo
from app.modules.montador.services import skills_ia
from app.modules.montador.services.ambientes import ESTILOS_PADRAO


def test_todo_tipo_de_comodo_tem_skill_com_essencial():
    for tipo in get_args(TipoComodo):
        assert "## Essencial" in skills_ia.skill_do_comodo(tipo), tipo


def test_estilos_padrao_tem_skill_e_estilo_novo_fica_sem():
    for estilo in ESTILOS_PADRAO:
        assert skills_ia.skill_do_estilo(estilo.id).startswith("# Estilo")
    assert skills_ia.skill_do_estilo("../../core/config") == ""


def test_metalon_so_na_skill_do_industrial():
    from typing import get_args as _args

    for tipo in _args(TipoComodo):
        assert "metalon" not in skills_ia.skill_do_comodo(tipo).lower(), tipo
    assert "## Metalon" in skills_ia.skill_do_estilo("industrial")


def test_metalon_sai_do_estilo_sem_metalon():
    from app.modules.montador.dtos.geracao_ia import ComposicaoIa
    from app.modules.montador.services.conferencia_ia import so_metalon_do_estilo

    claro, industrial = ESTILOS_PADRAO
    comp = ComposicaoIa.model_validate({"observacao": "", "elementos": [
        {"tipo": "metalon", "x": 0, "y": 0, "z": 0, "L": 800, "A": 1800, "P": 300},
        {"tipo": "nicho", "x": 0, "y": 0, "z": 0, "L": 400, "A": 400, "P": 300},
    ]})  # fmt: skip
    sem, cortes = so_metalon_do_estilo(comp, claro)
    assert [e.tipo for e in sem.elementos] == ["nicho"] and "não leva metalon" in cortes[0]
    assert so_metalon_do_estilo(comp, industrial) == (comp, [])
