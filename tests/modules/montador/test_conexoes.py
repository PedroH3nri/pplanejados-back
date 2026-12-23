import json
from pathlib import Path

import pytest

from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services.conexoes import conferir
from app.modules.montador.services.exemplos import NOMES, exemplos

AMB = {"L": 3000, "P": 2200, "A": 2700}


def caixa(id_, movel, **o):
    base = {
        "tipo": "caixa",
        "e": 18,
        "N": 1,
        "n": 0,
        "fundo": False,
        "L": 800,
        "A": 850,
        "P": 540,
        "x": 0,
        "y": 0,
    }
    return {"id": id_, "movel": movel, **base, **o}


def projeto(elementos, moveis=None, **amb):
    ids = sorted({e["movel"] for e in elementos})
    moveis = moveis or [{"id": m, "nome": f"Móvel {m}"} for m in ids]
    return Projeto.model_validate(
        {"nome": "Teste", "amb": AMB | amb, "moveis": moveis, "elementos": elementos}
    )


def titulos(conf, tipo=None):
    return [c.titulo for c in conf.conexoes if tipo is None or c.tipo == tipo]


@pytest.mark.parametrize("chave", list(NOMES))
def test_exemplos_abrem_com_tudo_encaixado(chave):
    conf = conferir(exemplos()[chave])
    assert conf.resumo == "Tudo encaixado", [c.detalhe for c in conf.conexoes if c.tipo != "ok"]
    assert conf.conexoes


def test_vao_curto_entre_balcao_e_aereo_sugere_subir():
    conf = conferir(projeto([caixa("e1", "m1"), caixa("e2", "m2", y=1400, A=650, P=350)]))
    (aviso,) = [c for c in conf.conexoes if c.tipo == "aviso"]
    assert aviso.titulo == "Vão de 550 mm"
    assert (aviso.correcao.movel, aviso.correcao.dy) == ("m2", 50)
    assert conf.resumo == "1 ponto para conferir"


def test_vao_sobre_o_cooktop_usa_o_minimo_do_projeto():
    tampo = {
        "id": "e2",
        "movel": "m1",
        "tipo": "painel",
        "orient": "horizontal",
        "mat": "pedra",
        "pedra": "carrara",
        "L": 800,
        "A": 20,
        "P": 600,
        "e": 20,
        "y": 850,
        "cooktop": 4,
    }
    aereo = caixa("e3", "m2", y=1490, A=650, P=350)
    curto = conferir(projeto([caixa("e1", "m1"), tampo, aereo]))
    assert "Vão de 620 mm" in titulos(curto, "aviso")
    ok = conferir(projeto([caixa("e1", "m1"), tampo, aereo], vaoCook=600))
    assert "Vão de 620 mm" in titulos(ok, "ok")


def test_colisao_entre_moveis():
    conf = conferir(projeto([caixa("e1", "m1"), caixa("e2", "m2", x=700)]))
    assert titulos(conf, "erro") == ["Colisão"]


def test_apoio_e_uniao_lateral():
    tampo = {
        "id": "e3",
        "movel": "m3",
        "tipo": "painel",
        "orient": "horizontal",
        "L": 1600,
        "A": 20,
        "P": 600,
        "e": 20,
        "y": 850,
    }
    conf = conferir(projeto([caixa("e1", "m1"), caixa("e2", "m2", x=800), tampo]))
    assert "Apoio" in titulos(conf, "ok")
    assert "União lateral" in titulos(conf, "ok")
    assert conf.resumo == "Tudo encaixado"


def test_folga_da_geladeira():
    geladeira = {
        "id": "e1",
        "movel": "m1",
        "tipo": "aparelho",
        "ap": "geladeira",
        "L": 700,
        "A": 1800,
        "P": 700,
    }
    conf = conferir(projeto([geladeira, caixa("e2", "m2", y=1810, A=400, P=350)]))
    (aviso,) = [c for c in conf.conexoes if c.tipo == "aviso"]
    assert aviso.titulo == "Folga de 10 mm"
    assert aviso.correcao.dy == 20


def test_corredor_da_ilha_curto():
    moveis = [{"id": "m1", "nome": "Balcão"}, {"id": "m2", "nome": "Ilha", "solto": "ilha"}]
    els = [caixa("e1", "m1", L=2000), caixa("e2", "m2", L=1500, z=1340, P=800)]
    conf = conferir(projeto(els, moveis))
    (aviso,) = [c for c in conf.conexoes if c.tipo == "aviso"]
    assert aviso.titulo == "Corredor de 800 mm"
    assert (aviso.correcao.movel, aviso.correcao.dz) == ("m2", 200)


def test_afastado_da_parede_e_fora_do_ambiente():
    conf = conferir(projeto([caixa("e1", "m1", z=100), caixa("e2", "m2", x=2600)]))
    afastado = next(c for c in conf.conexoes if c.titulo == "Afastado da parede")
    assert afastado.correcao.dz == -100
    assert titulos(conf, "erro") == ["Fora do ambiente"]


def test_sofa_em_l_nao_colide_com_a_mesa_no_canto_vazio():
    moveis = [
        {"id": "m1", "nome": "Sofá", "solto": "chao"},
        {"id": "m2", "nome": "Mesa", "solto": "chao"},
    ]
    sofa = {
        "id": "e1",
        "movel": "m1",
        "tipo": "aparelho",
        "ap": "sofa",
        "chaise": "esquerda",
        "L": 2800,
        "A": 850,
        "P": 1600,
        "z": 500,
    }
    mesa = caixa("e2", "m2", x=1300, z=520, L=900, A=400, P=500)
    assert "Colisão" not in titulos(conferir(projeto([sofa, mesa], moveis)))
    mesa_no_assento = caixa("e2", "m2", x=1300, z=1500, L=900, A=400, P=500)
    assert "Colisão" in titulos(conferir(projeto([sofa, mesa_no_assento], moveis)))


CASOS = json.loads((Path(__file__).parent / "casos" / "conexoes.json").read_text())


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_conferencia_igual_aos_casos_do_front(caso):
    conf = conferir(Projeto.model_validate(caso["projeto"]))
    assert conf.model_dump() == caso["esperado"]


def test_movel_em_cima_da_coluna_solta():
    coluna = {"id": "c1", "x": 400, "z": 300, "largura": 300, "prof": 300}
    planta = {"cantos": [[0, 0], [3000, 0], [3000, 2200], [0, 2200]], "colunas": [coluna]}
    conf = conferir(projeto([caixa("e1", "m1")], planta=planta))
    assert "Bate na coluna" in titulos(conf, "erro")
    planta["colunas"][0]["x"] = 2000
    assert "Bate na coluna" not in titulos(conferir(projeto([caixa("e1", "m1")], planta=planta)))


def _com_ponto(ponto, elemento=None):
    """Conferência de um balcão de 800 × 850 encostado na parede A com um ponto nela."""
    planta = {"cantos": [[0, 0], [3000, 0], [3000, 2200], [0, 2200]], "pontos": [ponto]}
    return conferir(projeto([elemento or caixa("e1", "m1")], planta=planta))


def test_ponto_com_tamanho_conta_a_borda_e_nao_so_o_centro():
    """Quadro com o centro fora do balcão, mas a borda dentro dele, fica escondido."""
    quadro = {"id": "q", "parede": 0, "x": 900, "y": 1000, "tipo": "quadro"}
    assert "Ponto escondido" not in titulos(_com_ponto(quadro))
    com_tamanho = quadro | {"x": 900, "y": 1000, "ocupa": {"largura": 300, "altura": 400}}
    assert "Ponto escondido" in titulos(_com_ponto(com_tamanho))


def test_zona_morta_em_volta_do_ponto_tambem_precisa_ficar_livre():
    """Interruptor 60 mm acima do balcão passa; com 150 mm de zona morta, fica escondido."""
    interruptor = {"id": "i", "parede": 0, "x": 400, "y": 960, "tipo": "interruptor"}
    interruptor["ocupa"] = {"largura": 50, "altura": 100}
    assert "Ponto escondido" not in titulos(_com_ponto(interruptor))
    assert "Ponto escondido" in titulos(_com_ponto(interruptor | {"zona": 150}))


def test_frente_do_quadro_precisa_de_700_mm_livres():
    """Mesa a 300 mm da parede, na frente do quadro, tapa o acesso."""
    quadro = {"id": "q", "parede": 0, "x": 400, "y": 600, "tipo": "quadro"}
    quadro["ocupa"] = {"largura": 300, "altura": 350}
    longe = caixa("e1", "m1", z=300, P=400)
    assert "Ponto escondido" in titulos(_com_ponto(quadro, longe))
    assert "Ponto escondido" not in titulos(_com_ponto(quadro | {"ocupa": None}, longe))


def test_recorte_da_tomada_sai_com_a_medida():
    """Tomada 4x2 atrás do balcão pede recorte de 120 × 70 mm."""
    tomada = {"id": "t", "parede": 0, "x": 400, "y": 300, "tipo": "tomada"}
    tomada["ocupa"] = {"largura": 100, "altura": 50}
    conf = _com_ponto(tomada)
    assert any("recorte de 120 × 70 mm" in c.detalhe for c in conf.conexoes)
