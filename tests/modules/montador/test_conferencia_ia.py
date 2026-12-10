"""Conferência dos elementos da IA: portas e gavetas avulsas, barra e ponto de personalidade."""

from app.modules.montador.dtos.ambientes import Estilo
from app.modules.montador.dtos.geracao_ia import ComposicaoIa, MovelArranjo
from app.modules.montador.services.conferencia_ia import (
    ao_nivel,
    conferir_movel,
    conferir_riqueza,
    medidas_da_tv,
    polegadas_da_tv,
)
from app.modules.montador.services.geracao_ia import acabamentos

MOVEL = MovelArranjo(
    nome="Estante", parede="A", inicio_mm=0, largura_mm=1200, altura_mm=2000,
    profundidade_mm=450, altura_do_chao_mm=0, intencao="Estante com nichos", porque="Livre.",
)  # fmt: skip
NICHO = {"tipo": "nicho", "x": 0, "y": 0, "z": 0, "L": 600, "A": 800, "P": 400}


def _estilo(personalidade="vidro"):
    """Estilo de teste com o ponto de personalidade pedido."""
    return Estilo(
        id="claro", nome="Claro", frente="carvalho-claro", interno="carvalho-claro",
        tampo="branco-dallas", puxador="perfil-al", personalidade=personalidade,
    )  # fmt: skip


def _conferir(*elementos, personalidade="vidro"):
    """Confere a composição com os elementos dados."""
    composicao = ComposicaoIa.model_validate({"elementos": list(elementos)})
    return conferir_movel(MOVEL, composicao, _estilo(personalidade))


def test_gavetas_e_porta_avulsas_no_vao_do_nicho():
    gavetas = {"tipo": "gavetas", "x": 18, "y": 18, "z": 0, "L": 564, "A": 300, "P": 400,
               "gavetas": 2, "trilho": "oculto"}  # fmt: skip
    porta = {"tipo": "porta", "x": 0, "y": 400, "z": 400, "L": 600, "A": 400, "lado": "cima"}
    elementos, problemas = _conferir(NICHO, gavetas, porta)
    assert problemas == []
    gav, prt = elementos[1], elementos[2]
    assert gav["tipo"] == "gavetas" and gav["G"] == 2 and gav["trilho"] == "oculto"
    assert (gav["fx0"], gav["fx1"], gav["fy0"], gav["fy1"]) == (0, 564, 0, 300)
    assert prt["tipo"] == "porta" and prt["e"] == 18 and "P" not in prt
    assert prt["cfgPortas"][0]["lado"] == "cima" and prt["puxModelo"] == "perfil-al"


def test_gavetas_e_porta_sem_nicho_sao_recusadas():
    gavetas = {"tipo": "gavetas", "x": 700, "y": 0, "z": 0, "L": 400, "A": 300, "P": 400,
               "gavetas": 2}  # fmt: skip
    porta = {"tipo": "porta", "x": 0, "y": 0, "z": 300, "L": 600, "A": 800}
    elementos, problemas = _conferir(NICHO, gavetas, porta)
    assert len(elementos) == 1
    assert "dentro do vão de um nicho" in problemas[0]
    assert "na frente do vão de um nicho" in problemas[1]


def test_barra_ocupa_o_tubo_fora_da_orientacao():
    barra = {"tipo": "barra", "x": 700, "y": 0, "z": 0, "comprimento": 1900, "orient": "vertical",
             "tubo": 40}  # fmt: skip
    elementos, problemas = _conferir(barra)
    assert problemas == []
    el = elementos[0]
    assert (el["tipo"], el["L"], el["orient"], el["tubo"]) == ("barra", 1900, "vertical", 40)
    assert "A" not in el and "P" not in el
    alta = barra | {"comprimento": 2100}
    assert "passa da altura" in _conferir(alta)[1][0]


def test_ponto_de_personalidade_do_estilo_no_elemento_marcado():
    caixa = {"tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 600, "A": 800, "P": 400, "portas": 2,
             "personalidade": True}  # fmt: skip
    (com_vidro,), _ = _conferir(caixa)
    assert {p["folha"] for p in com_vidro["cfgPortas"]} == {"vidro"}
    (palhinha,), _ = _conferir(caixa, personalidade="palhinha")
    assert palhinha["frente"] == "shaker" and palhinha["molMiolo"] == "palhinha"
    (nicho,), _ = _conferir(NICHO | {"personalidade": True}, personalidade="nicho")
    assert nicho["nichoEscuro"] is True and nicho["led"] == "prateleiras"
    painel = {"tipo": "painel", "orient": "vertical", "x": 0, "y": 0, "z": 0, "L": 1200,
              "A": 900, "P": 40, "personalidade": True}  # fmt: skip
    (ripado,), _ = _conferir(painel, personalidade="ripado")
    assert ripado["ripado"] is True and ripado["ripaP"] == 22
    (sem,), _ = _conferir(caixa | {"personalidade": False})
    assert {p["folha"] for p in sem["cfgPortas"]} == {"chapa"}


def test_forno_embutido_no_vao_do_nicho_e_aceito_mas_fora_dele_nao():
    forno = {"tipo": "aparelho", "ap": "forno", "x": 25, "y": 200, "z": 0, "L": 550, "A": 450,
             "P": 380}  # fmt: skip
    vazando = forno | {"x": 300}
    elementos, problemas = _conferir(NICHO, forno, vazando)
    assert [el["tipo"] for el in elementos] == ["nicho", "aparelho"]
    assert len(problemas) == 1 and "elemento 1 (nicho)" in problemas[0]


def test_cabideiro_dentro_da_caixa_e_aceito():
    caixa = {"tipo": "caixa", "x": 600, "y": 0, "z": 0, "L": 600, "A": 1900, "P": 450,
             "portas": 2}  # fmt: skip
    barra = {"tipo": "barra", "x": 618, "y": 1700, "z": 200, "comprimento": 564}
    elementos, problemas = _conferir(caixa, barra)
    assert problemas == [] and [el["tipo"] for el in elementos] == ["caixa", "barra"]


def test_nivel_economico_tira_vidro_led_e_metalon():
    caixa = {"tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 600, "A": 800, "P": 400,
             "portas": 1, "folha": "vidro", "led": True, "personalidade": True}  # fmt: skip
    metalon = {"tipo": "metalon", "x": 600, "y": 0, "z": 0, "L": 600, "A": 800, "P": 400}
    composicao = ComposicaoIa.model_validate({"elementos": [caixa, metalon]})
    assert ao_nivel(composicao, "intermediario") == (composicao, [])
    econ, cortes = ao_nivel(composicao, "economico")
    assert len(econ.elementos) == 1 and "metalon" in cortes[0]
    el = econ.elementos[0]
    assert (el.folha, el.led, el.personalidade) == ("chapa", False, False)


def test_acabamentos_levam_metalon_do_estilo_e_nivel():
    industrial = _estilo("metalon")
    assert "use os tipos metalon e barra" in acabamentos(industrial, "intermediario")
    vidro_e_metalon = _estilo("vidro").model_copy(update={"metalon": True})
    texto = acabamentos(vidro_e_metalon, "alto")
    assert "portas de vidro" in texto and "também leva metalon" in texto
    assert "alto padrão" in texto
    assert "nada de vidro" in acabamentos(vidro_e_metalon, "economico")


def test_gaveta_acima_do_alcance_e_descartada():
    baixo = {"tipo": "gaveteiro", "x": 0, "y": 0, "z": 0, "L": 600, "A": 800, "P": 400,
             "gavetas": 4}  # fmt: skip
    alto = {"tipo": "gaveteiro", "x": 600, "y": 1400, "z": 0, "L": 600, "A": 400, "P": 400,
            "gavetas": 2}  # fmt: skip
    elementos, problemas = _conferir(baixo, alto)
    assert len(elementos) == 1
    assert "estatura média" in problemas[0] and "1800 mm do chão" in problemas[0]


def test_interno_do_guarda_roupa_vira_colunas_e_gaveta_interna_alta_e_descartada():
    """Texto do interno vira as colunas da caixa; gaveta interna fora do alcance sai."""
    caixa = {"tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 1200, "A": 2000, "P": 450,
             "divisorias": 1, "portas": 2}  # fmt: skip
    ok = caixa | {"interno": "Cabideiro_Gaveteiro:3/cabideiro_longo/prateleiras:4"}
    elementos, problemas = _conferir(ok)
    assert problemas == []
    interno = elementos[0]["interno"]
    assert [i["tipo"] for i in interno] == ["cabideiro_gaveteiro", "cabideiro_longo"]
    assert interno[0]["gavetas"] == 3
    _, problemas = _conferir(caixa | {"interno": "cabideiro_magico"})
    assert "cabideiro_magico" in problemas[0]
    alta = caixa | {"y": 0, "A": 600, "interno": "cabideiro_gaveteiro:4"}
    movel_alto = MOVEL.model_copy(update={"altura_do_chao_mm": 1000})
    composicao = ComposicaoIa.model_validate({"elementos": [alta]})
    _, problemas = conferir_movel(movel_alto, composicao, _estilo())
    assert "estatura média" in problemas[0]


def test_caixa_com_4_portas_ganha_divisoria_para_cada_par_de_dobradicas():
    caixa = {"tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 1200, "A": 2000, "P": 450, "portas": 4}
    elementos, problemas = _conferir(caixa)
    assert problemas == []
    cx = elementos[0]
    assert cx["D"] == 1 and cx["n"] == 4
    assert [c["lado"] for c in cx["cfgPortas"]] == ["esquerda", "direita", "esquerda", "direita"]


def test_porta_avulsa_com_dobradica_no_meio_do_vao_e_recusada():
    nicho = NICHO | {"L": 1200}
    no_ar = {"tipo": "porta", "x": 300, "y": 0, "z": 400, "L": 300, "A": 800, "lado": "esquerda"}
    na_lateral = {"tipo": "porta", "x": 0, "y": 0, "z": 400, "L": 600, "A": 800, "lado": "esquerda"}
    _, problemas = _conferir(nicho, no_ar)
    assert len(problemas) == 1 and "dobradiça" in problemas[0]
    _, problemas = _conferir(nicho, na_lateral)
    assert problemas == []


def test_porta_acima_do_alcance_e_descartada():
    baixa = {"tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 600, "A": 2000, "P": 450, "portas": 2}
    maleiro = MOVEL.model_copy(update={"altura_do_chao_mm": 2000, "altura_mm": 500})
    alta = {"tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 600, "A": 500, "P": 450, "portas": 2}
    aberta = alta | {"portas": 0}
    assert _conferir(baixa)[1] == []
    _, problemas = conferir_movel(
        maleiro, ComposicaoIa.model_validate({"elementos": [alta, aberta]}), _estilo()
    )
    assert len(problemas) == 1 and "2000 mm do chão" in problemas[0]


def test_polegadas_da_tv_nas_preferencias():
    assert polegadas_da_tv("tv de 50 polegadas, led amarelo") == 50
    assert polegadas_da_tv('TV 65" no painel') == 65
    assert polegadas_da_tv("TV de 55 pol") == 55
    assert polegadas_da_tv("painel de 2400 mm e 3 nichos") is None
    assert polegadas_da_tv("TV de 12 polegadas") is None
    assert medidas_da_tv(50) == (1107, 622)


def test_movel_grande_simples_demais_no_nivel_alto():
    uma = ComposicaoIa.model_validate({"elementos": [NICHO]})
    assert "simples demais" in conferir_riqueza(MOVEL, uma, "alto")[0]
    assert conferir_riqueza(MOVEL, uma, "economico") == []
    quatro = ComposicaoIa.model_validate(
        {
            "elementos": [
                NICHO,
                {**NICHO, "x": 600},
                {**NICHO, "y": 800},
                {**NICHO, "x": 600, "y": 800},
            ]
        }
    )
    assert conferir_riqueza(MOVEL, quatro, "alto") == []
    pequeno = MOVEL.model_copy(update={"largura_mm": 450})
    assert conferir_riqueza(pequeno, uma, "alto") == []
