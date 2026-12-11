"""Uso de cada móvel: cama de verdade, cabeça livre, frentes livres, TV e espelho."""

from app.modules.montador.dtos.geracao_ia import ComposicaoIa, MovelArranjo
from app.modules.montador.services import ergonomia_ia as erg


def _movel(nome, largura=2400, prof=2100):
    """Móvel do arranjo."""
    return MovelArranjo.model_validate(
        {"nome": nome, "parede": "A", "inicio_mm": 0, "largura_mm": largura, "altura_mm": 2000,
         "profundidade_mm": prof, "intencao": "."}
    )  # fmt: skip


def _comp(*elementos):
    """Composição com os elementos dados."""
    return ComposicaoIa.model_validate({"elementos": list(elementos), "observacao": ""})


def _el(tipo, x, y, z, L, A, P, **mais):  # noqa: N803
    """Elemento da composição."""
    return {"tipo": tipo, "x": x, "y": y, "z": z, "L": L, "A": A, "P": P} | mais


CAMA = _el("aparelho", 420, 0, 60, 1580, 550, 1980, ap="cama")
CABECEIRA = _el("painel", 300, 0, 0, 1800, 1200, 40, orient="vertical")


def test_cama_feita_de_chapas_volta_para_a_ia():
    chapas = _comp(CABECEIRA, _el("painel", 300, 800, 40, 1800, 18, 1970, orient="horizontal"))
    assert "não tem a cama" in erg.cama_de_verdade(_movel("Cama"), chapas)[0]
    assert erg.cama_de_verdade(_movel("Cama"), _comp(CABECEIRA, CAMA)) == []


def test_nada_na_altura_da_cabeca_sobre_a_cama():
    prateleira = _el("nicho", 600, 1300, 0, 1200, 250, 250)
    assert "altura da cabeça" in erg.cabeca_livre(_movel("Cama"), _comp(CAMA, prateleira))[0]
    alta = prateleira | {"y": 1600}
    assert erg.cabeca_livre(_movel("Cama"), _comp(CAMA, CABECEIRA, alta)) == []


def test_tubo_na_frente_das_gavetas():
    gaveteiro = _el("gaveteiro", 0, 0, 0, 600, 700, 450, gavetas=3)
    tubo = {"tipo": "barra", "x": 0, "y": 300, "z": 450, "comprimento": 600, "tubo": 30}
    assert "não deixa abrir" in erg.frentes_livres(_comp(gaveteiro, tubo))[0]
    atras = tubo | {"y": 700}
    assert erg.frentes_livres(_comp(gaveteiro, atras)) == []


def test_armario_colado_na_tv_e_tv_dentro_do_painel():
    tv = _el("aparelho", 400, 800, 0, 1400, 800, 60, ap="tv")
    painel = _el("painel", 0, 0, 0, 2200, 2400, 30, orient="vertical")
    comp = erg.tv_na_frente_do_painel(_comp(painel, tv))
    assert comp.elementos[1].z == 30
    aereo = _el("caixa", 400, 1750, 30, 700, 600, 350, portas=2)
    assert "colado na TV" in erg.armario_longe_da_tv(_comp(tv, aereo))[0]
    rack = _el("caixa", 400, 200, 30, 1400, 400, 350, portas=2)
    assert erg.armario_longe_da_tv(_comp(tv, rack)) == []


def test_movel_do_espelho_precisa_de_folha_espelho():
    nicho = _el("nicho", 0, 0, 0, 600, 800, 100)
    sem = _comp(nicho)
    assert "não tem espelho" in erg.tem_espelho(_movel("Espelho", 600, 120), sem)[0]
    porta = {"tipo": "porta", "x": 0, "y": 0, "z": 100, "L": 600, "A": 800, "folha": "espelho"}
    assert erg.tem_espelho(_movel("Espelho", 600, 120), _comp(nicho, porta)) == []


def test_movel_que_diz_ter_aparelho_precisa_dele():
    vao = _movel("Vão da máquina com aéreo aberto", 700, 600)
    nicho = _el("nicho", 0, 0, 0, 700, 900, 600)
    assert "ap=lavadora" in erg.aparelhos_do_movel(vao, _comp(nicho))[0]
    maquina = _el("aparelho", 50, 0, 0, 600, 850, 600, ap="lavadora")
    assert erg.aparelhos_do_movel(vao, _comp(maquina)) == []
    atras = _movel("Prateleira com LED atrás do sofá", 1600, 250)
    assert erg.aparelhos_do_movel(atras, _comp(nicho)) == []
    gourmet = _movel("Churrasqueira em tijolo", 1000, 600)
    assert "ap=churrasqueira" in erg.aparelhos_do_movel(gourmet, _comp(nicho))[0]


def test_aparelho_fora_do_tamanho_real():
    sofa = _el("aparelho", 0, 0, 0, 900, 850, 950, ap="sofa")
    assert "L entre 1400 e 4000" in erg.aparelhos_no_tamanho(_comp(sofa))[0]
    bom = sofa | {"L": 2400}
    assert erg.aparelhos_no_tamanho(_comp(bom)) == []


def test_churrasqueira_no_chao_e_sofa_virado_para_o_comodo():
    churrasqueira = _el("aparelho", 0, 0, 0, 900, 1300, 600, ap="churrasqueira")
    assert erg.churrasqueira_no_chao(_movel("Churrasqueira", 900, 600), _comp(churrasqueira)) == []
    caixa = _el("caixa", 0, 0, 0, 900, 800, 600)
    em_cima = churrasqueira | {"y": 800, "A": 1000}
    msg = erg.churrasqueira_no_chao(_movel("Churrasqueira", 900, 600), _comp(caixa, em_cima))
    assert "vai no chão" in msg[0]


def test_sofa_da_ia_sai_virado_para_o_comodo():
    from app.modules.montador.services.ambientes import ESTILOS_PADRAO
    from app.modules.montador.services.conferencia_ia import converter

    sofa = _comp(_el("aparelho", 0, 0, 0, 2400, 850, 950, ap="sofa")).elementos[0]
    assert converter(sofa, ESTILOS_PADRAO[0], "e1")["rot"] == 180


def test_tv_pequena_sem_tamanho_pedido_volta_para_a_ia():
    from app.modules.montador.services.conferencia_ia import conferir_tv

    painel = _movel("Painel de TV", largura=1600, prof=150)
    mini = _comp(_el("aparelho", 0, 900, 20, 707, 400, 50, ap="tv"))
    boa = _comp(_el("aparelho", 0, 900, 20, 1218, 690, 50, ap="tv"))
    assert "55 polegadas" in conferir_tv(painel, mini, None)[0]
    assert conferir_tv(painel, boa, None) == []


def test_painel_estreito_demais_para_a_tv():
    from app.modules.montador.dtos.geracao_ia import ArranjoIa
    from app.modules.montador.services.conferencia_ia import painel_cabe_a_tv

    def arranjo(largura):
        """Arranjo com só o painel da TV."""
        return ArranjoIa.model_validate(
            {"resumo": ".", "moveis": [_movel("Painel de TV", largura, 150).model_dump()]}
        )

    assert "1418 mm" in painel_cabe_a_tv(arranjo(600), None)[0]
    assert painel_cabe_a_tv(arranjo(1500), None) == []
    assert "50 polegadas" in painel_cabe_a_tv(arranjo(1200), 50)[0]
