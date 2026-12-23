import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.modules.montador.dtos.planta import Planta
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services import planta as pl

CASOS = json.loads((Path(__file__).parent / "casos" / "planta.json").read_text())
RET = [[0, 0], [3600, 0], [3600, 2800], [0, 2800]]


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_geometria_igual_aos_casos_do_front(caso):
    p = Planta.model_validate(caso["planta"])
    esp, n = caso["esperado"], len(p.cantos)
    assert [pl.r1(w.comprimento) for w in pl.paredes(p.cantos)] == esp["comprimentos"]
    assert [pl.r1(pl.angulo_interno(p.cantos, i)) for i in range(n)] == esp["angulos"]
    assert pl.r1(pl.area(p.cantos)) == esp["area"]
    assert list(pl.caixa(p)) == esp["caixa"]
    assert [[pl.r1(pl.teto(p, i, x)) for x in (0, 500, 10000)] for i in range(n)] == esp["tetos"]
    assert [pl.trechos_livres(p, i) for i in range(n)] == esp["livres"]
    assert [[x, z, f, pl.dentro(p, x, z, f)] for x, z, f, _ in esp["dentro"]] == esp["dentro"]
    for op in esp["operacoes"]:
        mudar = pl.mudar_comprimento if op["op"] == "comprimento" else pl.mudar_angulo
        assert mudar(p.cantos, op["i"], op["valor"]) == op["cantos"]


def test_mudar_comprimento_mantem_o_comodo_fechado_e_em_esquadro():
    cantos = pl.mudar_comprimento(RET, 0, 4000)
    assert cantos == [[0, 0], [4000, 0], [4000, 2800], [0, 2800]]
    assert [pl.angulo_interno(cantos, i) for i in range(4)] == [90, 90, 90, 90]


def test_mudar_angulo_gira_as_paredes_seguintes_e_a_ultima_fecha():
    cantos = pl.mudar_angulo(RET, 1, 100)
    assert pl.r1(pl.angulo_interno(cantos, 1)) == 100
    assert pl.r1(pl.paredes(cantos)[1].comprimento) == 2800
    with pytest.raises(ValueError, match="sai das outras paredes"):
        pl.mudar_angulo(RET, 3, 100)


def test_teto_inclinado_entre_cantos_de_alturas_diferentes():
    p = Planta(cantos=RET, alturas={1: 2400})
    assert pl.teto(p, 0, 0) == 2700
    assert pl.teto(p, 0, 1800) == 2550
    assert pl.teto(p, 1, 0) == 2400


def test_trechos_livres_descontam_janela_alta_so_do_aereo():
    p = Planta(
        cantos=RET,
        aberturas=[
            {
                "id": "a1",
                "parede": 0,
                "tipo": "janela",
                "x": 1500,
                "largura": 1200,
                "altura": 1000,
                "peitoril": 1100,
            }
        ],
    )
    assert pl.trechos_livres(p, 0)["balcao"] == [[0, 3600]]
    assert pl.trechos_livres(p, 0)["aereo"] == [[0, 1500], [2700, 3600]]


def test_retangular_e_caixa_do_ambiente_antigo():
    p = pl.retangular(3000, 2200, 2600)
    assert pl.caixa(p) == (3000, 2200, 2600)


@pytest.mark.parametrize(
    ("dados", "erro"),
    [
        ({"cantos": [[0, 0], [0, 2800], [3600, 2800], [3600, 0]]}, "sentido horário"),
        ({"cantos": [[0, 0], [3600, 0], [0, 2800], [3600, 2800]]}, "sentido horário|cruzando"),
        ({"cantos": [[0, 0], [5, 0], [3600, 2800], [0, 2800]]}, "menos de 10 mm"),
        ({"cantos": RET, "alturas": {"7": 2500}}, "canto que não existe"),
        (
            {
                "cantos": RET,
                "pilares": [{"id": "p1", "parede": 9, "x": 0, "largura": 300, "prof": 200}],
            },
            "parede que não existe",
        ),
        (
            {
                "cantos": RET,
                "pilares": [{"id": "p1", "parede": 0, "x": 3500, "largura": 300, "prof": 200}],
            },
            "passa do fim da parede",
        ),
        (
            {
                "cantos": RET,
                "pontos": [{"id": "Q1", "parede": 0, "tipo": "tomada", "x": 10, "y": 300}],
            },
            "pattern",
        ),
        (
            {"cantos": RET, "moveis": [{"nome": "Balcão", "x0": 0, "z0": 0, "x1": 0, "z1": 600}]},
            "sem largura",
        ),
    ],
)
def test_planta_invalida_e_recusada(dados, erro):
    with pytest.raises(ValidationError, match=erro):
        Planta.model_validate(dados)


def test_projeto_aceita_a_planta_no_ambiente():
    projeto = Projeto.model_validate(
        {
            "nome": "Cozinha",
            "amb": {"L": 3600, "P": 2800, "A": 2700, "planta": {"cantos": RET}},
            "elementos": [],
        }
    )
    assert projeto.ambiente.planta.pe_direito == 2700


def test_planta_guarda_o_retrato_dos_moveis_vistos_de_cima():
    p = Planta(cantos=RET, moveis=[{"nome": "Balcão", "x0": 0, "z0": 0, "x1": 3000, "z1": 600}])
    assert p.moveis[0].x1 == 3000


def test_planta_grande_sem_limite_pratico_de_tamanho():
    """Galpão de 120 x 80 m é aceito: o tamanho do cômodo não tem limite prático."""
    planta = Planta(cantos=[[0, 0], [120_000, 0], [120_000, 80_000], [0, 80_000]])
    assert pl.area(planta.cantos) == 120_000 * 80_000


def test_planta_aceita_paredes_internas_e_recusa_trecho_zerado():
    """Parede interna saindo de uma parede é guardada; trecho sem comprimento é recusado."""
    cantos = [[0, 0], [4000, 0], [4000, 3000], [0, 3000]]
    planta = Planta(cantos=cantos, internas=[{"id": "w1", "pontos": [[2000, 0], [2000, 1800]]}])
    assert planta.internas[0].espessura == 100
    with pytest.raises(ValidationError):
        Planta(cantos=cantos, internas=[{"id": "w1", "pontos": [[2000, 0], [2000, 5]]}])


def test_coluna_solta_dentro_do_comodo_e_recusada_fora():
    """Coluna no meio do cômodo é guardada; com o centro fora das paredes, recusada."""
    coluna = {"id": "c1", "x": 1800, "z": 1400, "largura": 300, "prof": 300}
    assert Planta(cantos=RET, colunas=[coluna]).colunas[0].formato == "ret"
    with pytest.raises(ValidationError):
        Planta(cantos=RET, colunas=[coluna | {"x": 5000}])


def test_cor_das_paredes_geral_e_por_parede():
    """Cor geral e de uma parede (índice em texto, do JSON) ficam; parede inexistente não."""
    p = Planta.model_validate(
        {"cantos": RET, "corParede": "#f2eee8", "coresParede": {"1": "#33475b"}}
    )
    assert (p.cor_parede, p.cores_parede) == ("#f2eee8", {1: "#33475b"})
    with pytest.raises(ValidationError, match="não existe"):
        Planta.model_validate({"cantos": RET, "coresParede": {"9": "#33475b"}})
    with pytest.raises(ValidationError):
        Planta.model_validate({"cantos": RET, "corParede": "red; background:url(x)"})


def _com_pontos(*pontos):
    """Planta retangular de 3,6 × 2,8 m com os pontos dados."""
    return Planta.model_validate({"cantos": RET, "pontos": list(pontos)})


def test_pecas_da_hidraulica_entram_na_planta_e_so_guardam_o_que_tem():
    """Vaso, box e máquina passam no contrato; ponto comum continua sem os campos de peça."""
    planta = _com_pontos(
        {"id": "p1", "parede": 3, "x": 1300, "y": 0, "tipo": "vaso"},
        {"id": "p2", "parede": 2, "x": 800, "y": 0, "tipo": "box", "largura": 1200, "prof": 900},
        {"id": "p3", "parede": 1, "x": 1000, "y": 0, "tipo": "maquina", "modelo": "frontal"},
        {"id": "p4", "parede": 1, "x": 500, "y": 300, "tipo": "tomada"},
    )
    pontos = planta.model_dump(mode="json")["pontos"]
    assert pontos[1]["largura"] == 1200 and pontos[2]["modelo"] == "frontal"
    assert set(pontos[3]) == {"id", "parede", "x", "y", "tipo", "obs"}


@pytest.mark.parametrize(
    "ponto",
    [
        {"tipo": "box", "largura": 1200},
        {"tipo": "vaso", "prof": 900},
        {"tipo": "tomada", "dupla": True},
        {"tipo": "cuba", "modelo": "topo"},
        {"tipo": "ralo"},
    ],
)
def test_peca_da_hidraulica_com_campo_errado_e_recusada(ponto):
    """Box sem fundo, fundo fora do box, dupla fora da cuba e tipo desconhecido não passam."""
    with pytest.raises(ValidationError):
        _com_pontos({"id": "p1", "parede": 0, "x": 1000, "y": 0} | ponto)


def test_ponto_guarda_tamanho_zona_e_quanto_sai():
    """Tomada 4x2 com zona morta e saída guarda tudo; sem esses campos, nada a mais."""
    tomada = {"id": "t", "parede": 0, "x": 500, "y": 300, "tipo": "tomada", "variante": "4x2"}
    tomada |= {"ocupa": {"largura": 100, "altura": 50}, "zona": 20, "sai": 10}
    ponto = _com_pontos(tomada).model_dump(mode="json")["pontos"][0]
    assert ponto["ocupa"] == {"largura": 100, "altura": 50} and ponto["zona"] == 20


@pytest.mark.parametrize(
    ("ponto", "erro"),
    [
        ({"x": 3580}, "passa do fim"),
        ({"x": 20}, "passa do começo"),
        ({"y": 2780}, "passa do teto"),
        ({"y": 10}, "passaria do chão"),
    ],
)
def test_ponto_com_tamanho_nao_passa_da_parede(ponto, erro):
    """Um quadro de 300 × 400 não pode sair da parede A (3.600 × 2.700) por nenhum lado."""
    quadro = {"id": "q", "parede": 0, "x": 1000, "y": 1500, "tipo": "quadro"}
    with pytest.raises(ValidationError, match=erro):
        _com_pontos(quadro | {"ocupa": {"largura": 300, "altura": 400}} | ponto)


def test_tamanho_do_ponto_nao_vale_para_peca():
    """Vaso não tem tamanho de ponto nem zona morta (a peça tem as próprias medidas)."""
    with pytest.raises(ValidationError):
        _com_pontos({"id": "v", "parede": 0, "x": 1000, "y": 0, "tipo": "vaso", "zona": 100})
