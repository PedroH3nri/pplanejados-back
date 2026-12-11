"""Camada 2 da conferência: vizinhos, frentes, porta do cômodo, aéreos, TV, alinhamento."""

from app.modules.montador.dtos.geracao_ia import ArranjoIa, ComposicaoIa, ResumoPlanta
from app.modules.montador.services import vizinhanca_ia as viz
from app.modules.montador.services.conferencia_ia import (
    conferir_folhas,
    conferir_geladeira,
    conferir_umidade,
)

# Cômodo de 3600 x 3300: A no fundo (z=0), B à direita, C na frente, D à esquerda.
GEOMETRIA = {
    "A": {"origem": (0, 0), "direcao": (1, 0), "para_dentro": (0, 1), "comprimento": 3600},
    "B": {"origem": (3600, 0), "direcao": (0, 1), "para_dentro": (-1, 0), "comprimento": 3300},
    "C": {"origem": (3600, 3300), "direcao": (-1, 0), "para_dentro": (0, -1), "comprimento": 3600},
    "D": {"origem": (0, 3300), "direcao": (0, -1), "para_dentro": (1, 0), "comprimento": 3300},
}


def _planta(geometria=True, livre=None, aberturas=None):
    """Planta retangular com (ou sem) a geometria das paredes."""
    paredes = []
    for letra, g in GEOMETRIA.items():
        p = {"letra": letra, "comprimento": g["comprimento"], "diagonal": False}
        p["aberturas"] = (aberturas or {}).get(letra, [])
        p["livre_baixo"] = (livre or {}).get(letra, [])
        p["livre_alto"] = (livre or {}).get(letra, [])
        if geometria:
            p |= {k: g[k] for k in ("origem", "direcao", "para_dentro")}
        paredes.append(p)
    return ResumoPlanta.model_validate({"pe_direito": 2700, "paredes": paredes})


def _movel(nome, parede, inicio, largura, prof, altura=2000, chao=0, intencao="."):
    """Móvel do arranjo."""
    return {
        "nome": nome, "parede": parede, "inicio_mm": inicio, "largura_mm": largura,
        "altura_mm": altura, "profundidade_mm": prof, "altura_do_chao_mm": chao,
        "intencao": intencao,
    }  # fmt: skip


def _arranjo(*moveis):
    """Arranjo com os móveis dados."""
    return ArranjoIa.model_validate({"resumo": "", "moveis": list(moveis)})


def test_movel_que_bate_no_canto_volta_para_a_ia():
    arranjo = _arranjo(_movel("Armário", "A", 0, 1000, 600), _movel("Estante", "D", 2800, 500, 600))
    bloqueantes, _ = viz.conflitos_do_arranjo(_planta(), arranjo)
    assert any("Estante (parede D) bate em Armário (parede A) no canto" in b for b in bloqueantes)


def test_movel_na_frente_do_armario():
    arranjo = _arranjo(
        _movel("Guarda-roupa", "A", 0, 2000, 600, 2400), _movel("Estante", "D", 2000, 600, 350)
    )
    bloqueantes, _ = viz.conflitos_do_arranjo(_planta(), arranjo)
    assert any("Estante (parede D) bloqueia a frente de Guarda-roupa" in b for b in bloqueantes)


def test_canto_em_l_da_cozinha_pode():
    arranjo = _arranjo(
        _movel("Balcão da pia", "A", 0, 2000, 600, 900),
        _movel("Balcão do cooktop", "D", 2700, 600, 600, 900),
    )
    bloqueantes, _ = viz.conflitos_do_arranjo(_planta(), arranjo)
    assert not [b for b in bloqueantes if "bloqueia a frente" in b]


def test_tv_de_frente_para_a_cama_e_no_eixo():
    cama = _movel("Cama de casal", "A", 1000, 1600, 2100, 1000)
    lado = _arranjo(cama, _movel("Painel de TV", "B", 1000, 1800, 150))
    bloqueantes, _ = viz.conflitos_do_arranjo(_planta(), lado)
    assert any("não fica de frente" in b and "parede C" in b for b in bloqueantes)
    torta = _arranjo(cama, _movel("Painel de TV", "C", 0, 1000, 150))
    bloqueantes, _ = viz.conflitos_do_arranjo(_planta(), torta)
    assert any("1300 mm fora do eixo" in b for b in bloqueantes)
    certa = _arranjo(cama, _movel("Painel de TV", "C", 1000, 1600, 150))
    assert not [b for b in viz.conflitos_do_arranjo(_planta(), certa)[0] if "TV" in b]


def test_parede_vazia_nao_e_problema_e_alinhamento():
    planta = _planta(livre={"B": [[0, 3300]]})
    arranjo = _arranjo(
        _movel("Armário 1", "D", 0, 800, 600, 2100), _movel("Armário 2", "D", 800, 800, 600, 2150)
    )
    bloqueantes, avisos = viz.conflitos_do_arranjo(planta, arranjo)
    assert bloqueantes == []
    assert avisos == [
        "Armário 1 e Armário 2 (parede D) têm topos com 50 mm de diferença: alinhe os dois ou "
        "marque o degrau."
    ]


def test_movel_no_giro_da_porta_do_comodo():
    porta = {"tipo": "porta", "inicio": 2000, "largura": 800}
    planta = _planta(aberturas={"C": [porta]})
    mesa = _movel("Mesa", "D", 900, 1200, 700, 750)
    longe = _arranjo(mesa, _movel("Cômoda", "B", 0, 1000, 500, 900))
    assert viz.conflitos_do_arranjo(planta, longe)[0] == []
    colada = _arranjo(_movel("Mesa", "D", 0, 1200, 700, 750))
    assert "200 mm de folga" in viz.conflitos_do_arranjo(planta, colada)[0][0]
    giro = _arranjo(_movel("Escrivaninha", "D", 400, 1000, 900, 750))
    bloqueantes, _ = viz.conflitos_do_arranjo(planta, giro)
    assert any(
        "Escrivaninha (parede D) fica no giro da porta da parede C" in b for b in bloqueantes
    )
    aereo = _arranjo(_movel("Prateleira alta", "D", 400, 1000, 900, 300, 2200))
    assert viz.conflitos_do_arranjo(planta, aereo)[0] == []


def test_porta_que_abre_para_fora_so_pede_passagem():
    porta = {"tipo": "porta", "inicio": 2000, "largura": 900, "abre": "fora", "lado": "dir"}
    planta = _planta(aberturas={"C": [porta]})
    perto = _arranjo(_movel("Cômoda", "D", 700, 1000, 800, 900))
    assert viz.conflitos_do_arranjo(planta, perto)[0] == []
    dentro = _planta(aberturas={"C": [porta | {"abre": "dentro"}]})
    assert viz.conflitos_do_arranjo(dentro, perto)[0]


def test_torre_nao_ocupa_a_ponta_do_balcao_no_canto():
    balcao = _movel("Balcão da pia", "A", 0, 3600, 600, 900)
    torre = _arranjo(balcao, _movel("Torre quente", "B", 1000, 700, 600, 2400))
    bloqueantes, _ = viz.conflitos_do_arranjo(_planta(), torre)
    esperado = "Torre quente (parede B) bloqueia a frente de Balcão da pia"
    assert any(esperado in b for b in bloqueantes)


def test_aereo_so_sobre_bancada():
    solto = _arranjo(_movel("Aéreo", "A", 0, 1200, 350, 700, 1500))
    bloqueantes, _ = viz.conflitos_do_arranjo(_planta(), solto)
    assert any("aéreo sem balcão" in b for b in bloqueantes)
    certo = _arranjo(
        _movel("Balcão", "A", 0, 1200, 600, 900), _movel("Aéreo", "A", 0, 1200, 350, 700, 1500)
    )
    assert viz.conflitos_do_arranjo(_planta(), certo)[0] == []
    maquina = _arranjo(_movel("Aéreo", "A", 0, 700, 350, 700, 1500, "sobre a máquina de lavar"))
    assert viz.conflitos_do_arranjo(_planta(), maquina)[0] == []


def test_porta_que_bate_no_vizinho_ao_abrir():
    arranjo = _arranjo(
        _movel("Balcão", "A", 0, 1200, 600, 900), _movel("Torre", "D", 2300, 400, 600, 2000)
    )
    porta = {"tipo": "porta", "x": 0, "y": 100, "z": 600, "L": 400, "A": 700}
    longe = {"tipo": "porta", "x": 800, "y": 100, "z": 600, "L": 400, "A": 700}
    composicao = ComposicaoIa.model_validate({"elementos": [porta, longe]})
    problemas = viz.aberturas_que_batem(_planta(), arranjo, 0, composicao)
    assert problemas == [
        "Elemento 1 (porta): ao abrir bate em Torre (parede D). Afaste do canto com um tampão, "
        "troque por nicho aberto ou mude o lado de abrir."
    ]


def test_sem_geometria_nada_e_conferido():
    arranjo = _arranjo(_movel("Armário", "A", 0, 1000, 600), _movel("Estante", "D", 2800, 500, 600))
    assert viz.conflitos_do_arranjo(_planta(geometria=False), arranjo) == ([], [])


def test_folha_de_porta_e_nicho_em_area_umida():
    caixa = {"tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 1400, "A": 700, "P": 550, "portas": 2}
    estreita = {"tipo": "porta", "x": 0, "y": 0, "z": 0, "L": 200, "A": 700}
    nicho = {"tipo": "nicho", "x": 1400, "y": 0, "z": 0, "L": 400, "A": 700, "P": 550}
    fechado = {"tipo": "nicho", "x": 1800, "y": 0, "z": 0, "L": 400, "A": 700, "P": 550}
    gavetas = {"tipo": "gavetas", "x": 1800, "y": 0, "z": 550, "L": 400, "A": 700, "P": 500,
               "gavetas": 3}  # fmt: skip
    composicao = ComposicaoIa.model_validate(
        {"elementos": [caixa, estreita, nicho, fechado, gavetas]}
    )
    folhas = conferir_folhas(composicao)
    assert [f.split(":")[0] for f in folhas] == ["Elemento 1 (caixa)", "Elemento 2 (porta)"]
    assert "700 mm" in folhas[0] and "200 mm" in folhas[1]
    movel = _arranjo(_movel("Balcão", "A", 0, 2200, 600, 900)).moveis[0]
    assert [u.split(":")[0] for u in conferir_umidade(movel, composicao, "cozinha")] == [
        "Elemento 3 (nicho)"
    ]
    assert conferir_umidade(movel, composicao, "sala") == []


def test_geladeira_fica_a_mostra():
    geladeira = {"tipo": "aparelho", "x": 25, "y": 0, "z": 0, "L": 700, "A": 1800, "P": 650,
                 "ap": "geladeira"}  # fmt: skip
    nicho = {"tipo": "nicho", "x": 0, "y": 0, "z": 0, "L": 750, "A": 2400, "P": 700}
    porta = {"tipo": "porta", "x": 0, "y": 0, "z": 680, "L": 750, "A": 1850}
    fechada = ComposicaoIa.model_validate({"elementos": [nicho, geladeira, porta]})
    assert [p.split(":")[0] for p in conferir_geladeira(fechada)] == ["Elemento 3 (porta)"]
    aberta = ComposicaoIa.model_validate({"elementos": [nicho, geladeira]})
    assert conferir_geladeira(aberta) == []


def test_sofa_de_frente_para_a_tv_e_na_distancia_certa():
    tv = _movel("Painel de TV", "A", 1000, 1800, 150, 2400)
    encostado = _arranjo(tv, _movel("Sofá", "C", 600, 2200, 900, 900))
    longe = viz.conflitos_do_arranjo(_planta(), encostado)[0]
    assert any("a 2250 mm da TV" in b for b in longe) is False
    assert viz.sofa_de_frente_para_tv(viz.postos(_planta(), encostado)[0]) == []
    torto = _arranjo(tv, _movel("Sofá", "C", 800, 2200, 900, 900))
    msg = viz.sofa_de_frente_para_tv(viz.postos(_planta(), torto)[0])
    assert "200 mm fora do eixo" in msg[0] and "inicio_mm = 600" in msg[0]
    fundo = _arranjo(tv, _movel("Sofá", "C", 600, 2200, 500, 900))
    msg = viz.sofa_de_frente_para_tv(viz.postos(_planta(), fundo)[0])
    assert "fica a 2650 mm da TV" in msg[0] and "profundidade_mm = 1150" in msg[0]
    de_lado = _arranjo(tv, _movel("Sofá", "B", 800, 2000, 900, 900))
    assert "parede oposta" in viz.sofa_de_frente_para_tv(viz.postos(_planta(), de_lado)[0])[0]


def test_movel_alto_na_frente_de_quem_entra():
    porta = {"tipo": "porta", "inicio": 2600, "largura": 800}
    planta = _planta(aberturas={"C": [porta]})
    armario = _arranjo(_movel("Guarda-roupa", "D", 600, 700, 600, 2400))
    assert any("na frente de quem entra" in b for b in viz.conflitos_do_arranjo(planta, armario)[0])
    baixo = _arranjo(_movel("Cômoda", "D", 600, 700, 500, 900))
    assert not any("quem entra" in b for b in viz.conflitos_do_arranjo(planta, baixo)[0])


def test_movel_alto_colado_na_porta_da_mesma_parede():
    porta = {"tipo": "porta", "inicio": 200, "largura": 800}
    planta = _planta(aberturas={"C": [porta]})
    painel = _arranjo(_movel("Painel de TV", "C", 1200, 1100, 150, 2400))
    assert any("colado na porta (200 mm)" in b for b in viz.conflitos_do_arranjo(planta, painel)[0])
    longe = _arranjo(_movel("Painel de TV", "C", 1700, 1100, 150, 2400))
    assert not any("colado na porta" in b for b in viz.conflitos_do_arranjo(planta, longe)[0])
