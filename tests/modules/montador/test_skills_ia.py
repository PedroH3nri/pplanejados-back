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
