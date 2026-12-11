"""Rubrica de design: foco claro, linhas alinhadas e contenção sobem a nota."""

from app.modules.montador.dtos.geracao_ia import ArranjoIa, ComposicaoIa, ResumoPlanta
from app.modules.montador.services.rubrica_ia import avaliar


def _movel(nome, altura, chao=0):
    """Móvel do arranjo só com o que a rubrica usa."""
    return {
        "nome": nome, "parede": "A", "inicio_mm": 0, "largura_mm": 1200, "altura_mm": altura,
        "profundidade_mm": 500, "altura_do_chao_mm": chao, "intencao": "x",
    }  # fmt: skip


def _caixa(x, largura=600, **opcoes):
    """Caixa com portas, lisa a menos que as opções digam outra coisa."""
    return {"tipo": "caixa", "x": x, "y": 0, "z": 0, "L": largura, "A": 2000, "P": 500,
            "portas": 2} | opcoes  # fmt: skip


def _nicho(x, **opcoes):
    """Nicho aberto."""
    return {"tipo": "nicho", "x": x, "y": 0, "z": 0, "L": 600, "A": 800, "P": 350} | opcoes


def _comp(*elementos):
    """Composição validada."""
    return ComposicaoIa.model_validate({"elementos": list(elementos)})


def test_projeto_assinado_tem_nota_maior_que_caixas_genericas():
    arranjo = ArranjoIa.model_validate(
        {"moveis": [_movel("Guarda-roupa", 2600), _movel("Estante", 2600), _movel("Rack", 550)]}
    )
    assinado = [
        _comp(_caixa(0), _caixa(600), _caixa(1200), _nicho(1800, led=True, fundo_escuro=True)),
        _comp(
            *[_nicho(i * 600, led=True) for i in range(2)],
            _caixa(1200, folha="vidro", led=True),
            {
                "tipo": "painel",
                "orient": "vertical",
                "x": 0,
                "y": 0,
                "z": 0,
                "L": 1800,
                "A": 2000,
                "P": 25,
                "ripado": True,
                "cor": "contraste",
            },
            _caixa(1800, led=True),
        ),  # fmt: skip
        _comp(_caixa(0, largura=600), _nicho(600, fundo_escuro=True), _caixa(1200)),
    ]
    generico = [_comp(_caixa(0, largura=2400)), _comp(_caixa(0, largura=1700)), _comp(_caixa(0))]
    bom = avaliar(arranjo, assinado)
    ruim = avaliar(arranjo, generico)
    assert bom["nota"] > ruim["nota"] + 25
    assert ruim["criterios"]["foco"]["nota"] == 0
    assert bom["criterios"]["repeticao"]["nota"] == 100


def test_topos_desalinhados_perdem_nas_linhas():
    alinhado = ArranjoIa.model_validate({"moveis": [_movel("A", 2600), _movel("B", 2610)]})
    torto = ArranjoIa.model_validate({"moveis": [_movel("A", 2600), _movel("B", 2400)]})
    comps = [_comp(_caixa(0)), _comp(_caixa(0))]
    assert avaliar(alinhado, comps)["criterios"]["linhas"]["nota"] == 100
    assert avaliar(torto, comps)["criterios"]["linhas"]["nota"] == 50


def test_vidro_espalhado_perde_na_contencao():
    arranjo = ArranjoIa.model_validate({"moveis": [_movel("A", 2600), _movel("B", 2600)]})
    comps = [_comp(_caixa(0, folha="vidro")), _comp(_caixa(0, folha="vidro"))]
    assert avaliar(arranjo, comps)["criterios"]["contencao"]["nota"] == 75


PORTA = {"tipo": "porta", "inicio": 1200, "largura": 700}


def _banheiro():
    """Banheiro de 2000 x 1500 com a porta na parede C, geometria completa."""
    paredes = [
        ("A", 2000, (0, 0), (1, 0), (0, 1)),
        ("B", 1500, (2000, 0), (0, 1), (-1, 0)),
        ("C", 2000, (2000, 1500), (-1, 0), (0, -1)),
        ("D", 1500, (0, 1500), (0, -1), (1, 0)),
    ]
    return ResumoPlanta.model_validate({
        "pe_direito": 2600,
        "paredes": [
            {"letra": letra, "comprimento": c, "diagonal": False, "origem": o, "direcao": d,
             "para_dentro": p,
             "aberturas": [PORTA] if letra == "C" else []}
            for letra, c, o, d, p in paredes
        ],
    })  # fmt: skip


def test_banheiro_lotado_perde_na_medida_e_na_circulacao():
    enxuto = ArranjoIa.model_validate({"moveis": [_movel("Gabinete", 850)]})
    lotado = ArranjoIa.model_validate(
        {"moveis": [_movel("Armário", 2500) | {"largura_mm": 2000},
                    _movel("Armário 2", 2500) | {"parede": "C", "largura_mm": 2000}]}
    )  # fmt: skip
    comps = [_comp(_caixa(0))]
    bom = avaliar(enxuto, comps, "banheiro", _banheiro())["criterios"]
    ruim = avaliar(lotado, comps * 2, "banheiro", _banheiro())["criterios"]
    assert bom["medida"]["nota"] == 100 and bom["circulacao"]["nota"] == 100
    assert ruim["medida"]["nota"] == 0
    assert ruim["circulacao"]["nota"] < 100
