import pytest
from pydantic import TypeAdapter, ValidationError

from app.modules.montador.dtos.calculo import ParametrosCusto
from app.modules.montador.dtos.projeto import Elemento, Projeto
from app.modules.montador.services.corte import lista_de_corte, plano_corte
from app.modules.montador.services.custo import custo
from app.modules.montador.services.geometria import pecas_giradas, pecas_no_ambiente

elemento = TypeAdapter(Elemento)


@pytest.mark.parametrize(
    ("orient", "caixa"),
    [
        ("horizontal", (0, 800, 0, 30, 0, 30)),
        ("vertical", (0, 30, 0, 800, 0, 30)),
        ("profundidade", (0, 30, 0, 30, 0, 800)),
    ],
)
def test_barra_de_metalon_e_um_tubo_no_eixo_da_orientacao(orient, caixa):
    el = elemento.validate_python(
        {"id": "e1", "tipo": "barra", "L": 800, "tubo": 30, "orient": orient}
    )
    (p,) = pecas_giradas(el)
    assert p.g == "barra-met"
    assert (p.x0, p.x1, p.y0, p.y1, p.z0, p.z1) == caixa


def test_barra_girada_mantem_a_pegada():
    el = elemento.validate_python(
        {"id": "e1", "tipo": "barra", "L": 800, "tubo": 30, "rot": 90, "x": 100}
    )
    (p,) = pecas_no_ambiente(el)
    assert (p.x1 - p.x0, p.z1 - p.z0) == (30, 800)


def test_barra_recusa_bitola_fora_da_lista():
    with pytest.raises(ValidationError):
        elemento.validate_python({"id": "e1", "tipo": "barra", "L": 800, "tubo": 33})


def test_barra_conta_a_hora_de_uma_peca():
    """A barra é peça da estrutura (0,1 h), não um móvel (0,5 h); o front confere o mesmo valor."""
    barras = [{"id": f"e{i}", "tipo": "barra", "L": 900, "tubo": 30} for i in range(1, 22)]
    projeto = Projeto.model_validate({"nome": "Estante", "elementos": barras})
    _, preco = custo(projeto, [], [], ParametrosCusto())
    assert preco.horas_marcenaria == 2.1


def test_barras_somam_por_bitola_em_barras_de_6_m():
    projeto = Projeto.model_validate(
        {
            "nome": "Estante",
            "elementos": [
                {"id": f"e{i}", "tipo": "barra", "L": 2000, "tubo": 30, "orient": "vertical"}
                for i in range(1, 5)
            ]
            + [{"id": "e9", "tipo": "barra", "L": 900, "tubo": 20}],
        }
    )
    pecas = lista_de_corte(projeto)
    assert pecas == []
    linhas, _ = custo(projeto, pecas, plano_corte(pecas, []), ParametrosCusto())
    metalon = {ln.nome: ln.qtd for ln in linhas if ln.grupo == "Metalon"}
    assert metalon == {
        "Tubo de metalon 30 × 30 mm (barra de 6 m)": 2,
        "Tubo de metalon 20 × 20 mm (barra de 6 m)": 1,
    }


@pytest.mark.parametrize("ap", ["cuba", "cubadupla"])
def test_cuba_e_eletrodomestico_com_bacia_abaixo_do_tampo(ap):
    el = elemento.validate_python(
        {"id": "e1", "tipo": "aparelho", "ap": ap, "L": 500, "A": 320, "P": 470}
    )
    pecas = pecas_giradas(el)
    assert any(p.g == "cuba" and p.y0 < 0 for p in pecas)
    assert max(p.y1 for p in pecas) == 320


def test_dobradica_da_porta_arredondada_fica_depois_da_curva():
    el = elemento.validate_python(
        {
            "id": "e1",
            "tipo": "caixa",
            "L": 900,
            "A": 800,
            "P": 400,
            "e": 18,
            "n": 1,
            "raio": 150,
            "cfgPortas": [{"lado": "esquerda", "dob": 2}],
        }
    )
    dob = [p for p in pecas_giradas(el) if p.g == "dobradica"]
    centros = sorted((p.y0 + p.y1) / 2 for p in dob)
    assert centros[0] >= 150 + 50
    assert centros[-1] <= 800 - 150 - 50
