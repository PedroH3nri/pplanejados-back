"""Programa do cômodo: essencial, zonas da cozinha, mesa e janela, cama e TV no eixo."""

from app.modules.montador.dtos.geracao_ia import ArranjoIa, ComposicaoIa, PainelIa, ResumoPlanta
from app.modules.montador.services import programa_ia as prog

# Cômodo de 3600 x 3300: A no fundo (z=0), B à direita, C na frente, D à esquerda.
GEOMETRIA = {
    "A": ((0, 0), (1, 0), (0, 1), 3600),
    "B": ((3600, 0), (0, 1), (-1, 0), 3300),
    "C": ((3600, 3300), (-1, 0), (0, -1), 3600),
    "D": ((0, 3300), (0, -1), (1, 0), 3300),
}


def _planta(aberturas=None):
    """Planta retangular com geometria e as aberturas dadas por parede."""
    paredes = [
        {"letra": letra, "comprimento": c, "diagonal": False, "origem": o, "direcao": d,
         "para_dentro": p, "aberturas": (aberturas or {}).get(letra, [])}
        for letra, (o, d, p, c) in GEOMETRIA.items()
    ]  # fmt: skip
    return ResumoPlanta.model_validate({"pe_direito": 2700, "paredes": paredes})


def _movel(nome, parede, inicio, largura, prof=600, altura=2000, intencao="."):
    """Móvel do arranjo."""
    return {
        "nome": nome, "parede": parede, "inicio_mm": inicio, "largura_mm": largura,
        "altura_mm": altura, "profundidade_mm": prof, "altura_do_chao_mm": 0,
        "intencao": intencao,
    }  # fmt: skip


def _arranjo(*moveis):
    """Arranjo com os móveis dados."""
    return ArranjoIa.model_validate({"resumo": "", "moveis": list(moveis)})


def _ap(ap, x, largura, y=0, altura=500):
    """Aparelho na composição."""
    return {
        "tipo": "aparelho",
        "ap": ap,
        "x": x,
        "y": y,
        "z": 0,
        "L": largura,
        "A": altura,
        "P": 500,
    }


def test_quarto_sem_guarda_roupa_e_sala_sem_sofa():
    so_cama = _arranjo(_movel("Cama de casal", "A", 1000, 1800, 2100, 1000))
    assert prog.essenciais_faltando("quarto_solteiro", so_cama) == [
        "Falta guarda-roupa: é o essencial deste cômodo. Inclua e desenhe bem, com cara de "
        "planejado."
    ]
    completo = _arranjo(so_cama.moveis[0].model_dump(), _movel("Guarda-roupa", "D", 0, 1800))
    assert prog.essenciais_faltando("quarto_solteiro", completo) == []
    assert prog.essenciais_faltando("sala", so_cama)[0].startswith("Falta sofá")
    assert prog.essenciais_faltando("home_office", so_cama) == []


def test_forno_colado_na_adega():
    colado = _arranjo(_movel("Torre quente", "B", 600, 600), _movel("Adega", "B", 1200, 600))
    assert "Torre quente (quente) fica colado em Adega" in prog.calor_perto_do_frio(colado)[0]
    longe = _arranjo(_movel("Torre quente", "B", 600, 600), _movel("Geladeira", "B", 1400, 700))
    assert prog.calor_perto_do_frio(longe) == []


def test_mesa_com_a_janela_de_lado():
    planta = _planta({"A": [{"tipo": "janela", "inicio": 1000, "largura": 1200}]})
    de_frente = _arranjo(_movel("Escrivaninha", "A", 800, 1400, 600, 750))
    frente = prog.mesa_contra_a_janela("home_office", planta, de_frente)
    assert "de frente para a janela" in frente[0]
    de_costas = _arranjo(_movel("Mesa", "C", 800, 1400, 600, 750))
    assert "de costas" in prog.mesa_contra_a_janela("home_office", planta, de_costas)[0]
    de_lado = _arranjo(_movel("Escrivaninha", "B", 800, 1400, 600, 750))
    assert prog.mesa_contra_a_janela("home_office", planta, de_lado) == []
    assert prog.mesa_contra_a_janela("cozinha", planta, de_frente) == []


def test_cuba_e_cooktop_em_pontas_opostas_com_600_livres():
    tampo = {"tipo": "painel", "orient": "horizontal", "x": 0, "y": 880, "z": 0, "L": 2400,
             "A": 20, "P": 600, "pedra": True, "cuba": "simples", "cooktop": 4}  # fmt: skip
    painel = PainelIa.model_validate(tampo)
    campos = prog.posicionar_cuba_e_cooktop(painel, {})
    assert campos == {"cubaX": 335, "cooktopX": 2020}
    assert prog.conferir_zonas(ComposicaoIa.model_validate({"elementos": [tampo]})) == []
    curto = ComposicaoIa.model_validate({"elementos": [tampo | {"L": 1500}]})
    assert "precisa de 1830 mm" in prog.conferir_zonas(curto)[0]
    so_cuba = PainelIa.model_validate(tampo | {"cooktop": 0, "L": 900})
    assert prog.posicionar_cuba_e_cooktop(so_cuba, {}) == {"cubaX": 450}


def test_forno_encostado_na_adega_dentro_do_movel():
    junto = ComposicaoIa.model_validate(
        {"elementos": [_ap("forno", 0, 560), _ap("vinhos", 0, 560, y=550, altura=400)]}
    )
    assert (
        "Elemento 1 (forno) fica encostado no elemento 2 (vinhos)"
        in (prog.conferir_zonas(junto)[0])
    )
    separado = ComposicaoIa.model_validate(
        {"elementos": [_ap("forno", 0, 560), _ap("vinhos", 0, 560, y=800, altura=400)]}
    )
    assert prog.conferir_zonas(separado) == []


def test_cama_no_meio_e_tv_no_eixo():
    cama = _arranjo(_movel("Cama de casal", "A", 1000, 1800, 2100, 1000)).moveis[0]
    torta = ComposicaoIa.model_validate({"elementos": [_ap("cama", 0, 1400)]})
    assert "200 mm fora do meio" in prog.cama_no_centro(cama, torta)[0]
    certa = ComposicaoIa.model_validate({"elementos": [_ap("cama", 200, 1400)]})
    assert prog.cama_no_centro(cama, certa) == []
    arranjo = _arranjo(cama.model_dump(), _movel("Painel de TV", "C", 1000, 1800, 150))
    tv_torta = ComposicaoIa.model_validate({"elementos": [_ap("tv", 600, 1100)]})
    problemas = prog.tv_no_eixo(_planta(), arranjo, 1, tv_torta)
    assert problemas == [
        "A TV está 450 mm fora do eixo da cama: ponha o centro do aparelho tv em x = 700 "
        "(x da TV = 150)."
    ]
    tv_certa = ComposicaoIa.model_validate({"elementos": [_ap("tv", 150, 1100)]})
    assert prog.tv_no_eixo(_planta(), arranjo, 1, tv_certa) == []


def test_medidas_minimas_de_mesa_e_guarda_roupa_de_casal():
    arranjo = _arranjo(_movel("Escrivaninha", "A", 0, 750), _movel("Guarda-roupa", "D", 0, 1800))
    problemas = prog.medidas_minimas("quarto_casal", arranjo)
    assert "750 mm" in problemas[0] and "1800 mm" in problemas[1]
    bom = _arranjo(_movel("Escrivaninha", "A", 0, 1200), _movel("Guarda-roupa", "D", 0, 2400))
    assert prog.medidas_minimas("quarto_casal", bom) == []


def test_espelho_do_banheiro_no_eixo_do_gabinete():
    gabinete = _movel("Gabinete com cuba", "B", 300, 900, 500, 800)
    torto = _arranjo(gabinete, _movel("Espelho", "B", 0, 600, 30, 800))
    assert "centro em 750 mm" in prog.espelho_na_cuba("banheiro", torto)[0]
    certo = _arranjo(gabinete, _movel("Espelho", "B", 450, 600, 30, 800))
    assert prog.espelho_na_cuba("banheiro", certo) == []
    assert prog.essenciais_faltando("banheiro", _arranjo(gabinete))[0].startswith("Falta espelho")


def test_aereo_acompanha_a_bancada_inteira():
    balcao = _movel("Balcão da pia", "A", 0, 3000, 600, 900)
    aereo = _movel("Aéreo", "A", 0, 1800, 350, 700) | {"altura_do_chao_mm": 1500}
    curto = prog.aereo_acompanha_a_bancada("cozinha", _planta(), _arranjo(balcao, aereo))
    assert "1800 a 3000 mm" in curto[0]
    inteiro = aereo | {"largura_mm": 2900}
    assert prog.aereo_acompanha_a_bancada("cozinha", _planta(), _arranjo(balcao, inteiro)) == []
    assert prog.aereo_acompanha_a_bancada("sala", _planta(), _arranjo(balcao, aereo)) == []


def test_vaso_longe_do_box_e_cozinha_com_geladeira():
    vaso = _movel("Vaso", "A", 900, 400, 650, 800)
    colado = _arranjo(vaso, _movel("Box", "A", 0, 900, 900, 2000))
    assert "a 200 mm" in prog.vaso_com_espaco("banheiro", _planta(), colado)[0]
    longe = _arranjo(vaso | {"inicio_mm": 1300}, _movel("Box", "A", 0, 900, 900, 2000))
    assert prog.vaso_com_espaco("banheiro", _planta(), longe) == []
    balcao = _arranjo(_movel("Balcão da pia", "A", 0, 2000, 600, 900))
    assert prog.essenciais_faltando("cozinha", balcao)[0].startswith("Falta geladeira")
