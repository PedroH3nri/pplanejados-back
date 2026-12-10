"""Formato compacto da montagem: opções lidas, elementos expandidos, descartes e ida e volta."""

from app.modules.montador.dtos.geracao_ia import ComposicaoCompactaIa
from app.modules.montador.services.compacto_ia import compactar, expandir, ler_opcoes


def _compacta(*elementos):
    """Composição compacta com os elementos dados (caixa padrão onde faltar)."""
    base = {"x": 0, "y": 0, "z": 0, "L": 800, "A": 2000, "P": 600, "opcoes": ""}
    return ComposicaoCompactaIa.model_validate(
        {"elementos": [base | e for e in elementos], "observacao": "ok"}
    )


def test_le_opcoes_com_sim_nao_numeros_e_chave_sozinha():
    assert ler_opcoes("portas=2; folha=Vidro, led; abre_para_cima=nao;  ") == {
        "portas": 2, "folha": "vidro", "led": True, "abre_para_cima": False,
    }  # fmt: skip
    assert ler_opcoes("") == {}


def test_expande_cada_tipo_e_descarta_opcao_que_nao_existe():
    compacta = _compacta(
        {"tipo": "caixa", "opcoes": "portas=2; prateleiras=3; frente=shaker; miolo=palhinha"},
        {"tipo": "nicho", "opcoes": "portas=2"},
        {"tipo": "barra", "y": 1800, "z": 300, "L": 760, "A": 25, "P": 25},
        {"tipo": "porta", "z": 600, "P": 18, "opcoes": "lado=cima"},
        {"tipo": "gaveteiro", "opcoes": ""},
        {"tipo": "aparelho", "opcoes": "ap=geladeira"},
    )
    composicao, descartados = expandir(compacta)
    tipos = [el.tipo for el in composicao.elementos]
    assert tipos == ["caixa", "barra", "porta", "aparelho"]
    caixa, barra, porta, _ = composicao.elementos
    assert (caixa.portas, caixa.prateleiras, caixa.miolo) == (2, 3, "palhinha")
    assert (barra.orient, barra.comprimento, barra.tubo) == ("horizontal", 760, 25)
    assert porta.lado == "cima"
    assert "'portas' não existe" in descartados[0]
    assert descartados[1].startswith("Gaveteiro em x=0, y=0 descartado: gavetas")


def test_compactar_e_expandir_voltam_ao_mesmo():
    compacta = _compacta(
        {"tipo": "caixa", "opcoes": "portas=1; abre_para_cima=sim; folha=vidro"},
        {"tipo": "painel", "P": 18, "opcoes": "orient=vertical; cor=contraste"},
        {"tipo": "barra", "L": 30, "A": 1200, "P": 30, "opcoes": "tubo=30"},
    )
    composicao, _ = expandir(compacta)
    de_novo, descartados = expandir(compactar(composicao))
    assert de_novo == composicao and descartados == []
    assert compactar(composicao).elementos[0].opcoes == "portas=1; abre_para_cima=sim; folha=vidro"
