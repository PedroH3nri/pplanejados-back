import pytest
from pydantic import ValidationError

from app.modules.montador.dtos.projeto import Projeto

CAIXA = {
    "id": "e1",
    "tipo": "caixa",
    "L": 800,
    "A": 700,
    "P": 540,
    "e": 18,
    "D": 0,
    "N": 1,
    "n": 0,
    "R": 100,
    "fundo": True,
}


def projeto(**extra):
    base = {"nome": "Cozinha", "elementos": [CAIXA], "moveis": [{"id": "m1", "nome": "Balcão"}]}
    return {**base, **extra}


def test_projeto_valido_aceita_o_json_do_prototipo():
    p = Projeto.model_validate(projeto(ov={"e1/lateral-1": {"tex": "freijo"}}))
    assert p.elementos[0].largura == 800
    assert p.versao_esquema == 1


@pytest.mark.parametrize(
    "mudanca",
    [
        {"L": -1},
        {"L": 0},
        {"L": 20001},
        {"rot": 45},
        {"tipo": "foguete"},
        {"campo_estranho": 1},
        {"L": 30, "D": 1},
        {"A": 100, "N": 5},
        {"id": "E1; drop"},
    ],
)
def test_elemento_invalido_e_rejeitado(mudanca):
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[{**CAIXA, **mudanca}]))


def test_ids_repetidos_sao_rejeitados():
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[CAIXA, CAIXA]))


def test_movel_inexistente_e_rejeitado():
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[{**CAIXA, "movel": "m9"}]))


def test_chave_de_textura_mal_formada_e_rejeitada():
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(ov={"../etc": {"tex": "freijo"}}))


def test_limite_de_elementos():
    muitos = [{**CAIXA, "id": f"e{i}"} for i in range(2001)]
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=muitos))


CHAPA = {
    "id": "e2",
    "tipo": "painel",
    "L": 600,
    "A": 700,
    "P": 350,
    "e": 18,
    "x": 0,
    "y": 0,
    "z": 0,
}


@pytest.mark.parametrize("orient", ["lateral", "horizontal", "vertical"])
def test_chapa_aceita_as_tres_posicoes_do_montador(orient):
    """Chapa lateral, deitada e de frente são aceitas como o front grava."""
    p = Projeto.model_validate(projeto(elementos=[CAIXA, {**CHAPA, "orient": orient}]))
    assert p.elementos[1].orient == orient


@pytest.mark.parametrize(
    "mudanca", [{"orient": "frente"}, {"orient": "lateral", "e": 0}, {"orient": "lateral", "y": -1}]
)
def test_chapa_rejeita_posicao_ou_medida_invalida(mudanca):
    """Chapa com posição desconhecida, espessura zero ou abaixo do chão é recusada."""
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[CAIXA, {**CHAPA, **mudanca}]))


def test_chapa_encostada_dentro_entre_laterais_e_valida():
    """Resultado de "Encostar em > dentro, na base": base deitada entre duas laterais."""
    lat_esq = {**CHAPA, "id": "e1", "orient": "lateral"}
    lat_dir = {**CHAPA, "id": "e2", "orient": "lateral", "x": 582}
    base = {**CHAPA, "id": "e3", "orient": "horizontal", "L": 564, "x": 18}
    p = Projeto.model_validate(projeto(elementos=[lat_esq, lat_dir, base]))
    assert [e.orient for e in p.elementos] == ["lateral", "lateral", "horizontal"]


@pytest.mark.parametrize(
    "mudanca",
    [
        {"n": 1, "abertura": "correr"},
        {"n": 5, "abertura": "correr"},
        {"n": 1, "cfgPortas": [{"lado": "esquerda"}, {"lado": "direita"}]},
        {"n": 1, "cfgPortas": [{"lado": "baixo"}]},
        {"n": 1, "cfgPortas": [{"folha": "madeira"}]},
    ],
)
def test_caixa_rejeita_portas_invalidas(mudanca):
    """Correr só com 2 a 4 folhas; configuração não passa do número de portas nem inventa lado."""
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[{**CAIXA, **mudanca}]))


def test_gavetas_no_vao_exigem_frente_com_tamanho():
    """Gavetas num vão precisam de frente com largura e altura."""
    gav = {"id": "e9", "tipo": "gavetas", "L": 564, "A": 400, "P": 532, "G": 2}
    Projeto.model_validate(
        projeto(elementos=[{**gav, "fx0": -7, "fx1": 571, "fy0": -7, "fy1": 407}])
    )
    with pytest.raises(ValidationError):
        Projeto.model_validate(
            projeto(elementos=[{**gav, "fx0": 10, "fx1": 10, "fy0": 0, "fy1": 400}])
        )
