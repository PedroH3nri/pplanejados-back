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


def prateleira(**o):
    """Prateleira deitada solta dentro de um módulo."""
    base = {"id": "e2", "tipo": "painel", "orient": "horizontal", "papel": "prateleira"}
    return base | {"L": 764, "A": 18, "P": 500, "e": 18, "y": 300, "solta": True} | o


def test_prateleira_solta_guarda_o_espaco_minimo():
    """Prateleira solta do mapa dos vãos guarda o espaço mínimo pedido."""
    p = Projeto.model_validate(projeto(elementos=[CAIXA, prateleira(espMin=300)]))
    assert (p.elementos[1].solta, p.elementos[1].espaco_minimo) == (True, 300)


@pytest.mark.parametrize(
    "mudanca", [{"orient": "lateral"}, {"papel": "base"}, {"espMin": 10}, {"espMin": 5000}]
)
def test_prateleira_solta_invalida_e_recusada(mudanca):
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[CAIXA, prateleira(**mudanca)]))


def test_cabideiro_e_gaveta_interna_entram_no_projeto():
    """Cabideiro avulso e gavetas internas (atrás da porta) são aceitos."""
    cab = {"id": "e2", "tipo": "cabideiro", "x": 18, "y": 1700, "L": 764, "P": 500}
    gav = {"id": "e3", "tipo": "gavetas", "x": 18, "y": 118, "L": 764, "A": 549, "P": 500, "G": 3}
    gav |= {"interna": True, "fx0": 22, "fx1": 742, "fy0": 0, "fy1": 549, "puxModelo": "toque"}
    p = Projeto.model_validate(projeto(elementos=[CAIXA, cab, gav]))
    assert p.elementos[1].altura == 42
    assert p.elementos[2].interna is True


def test_grupos_com_nome_e_cadeado():
    """Elemento aponta para um grupo existente; grupo inexistente ou repetido é recusado."""
    grupo = {"id": "g1", "nome": "Guarda-roupa", "travado": True}
    p = Projeto.model_validate(projeto(grupos=[grupo], elementos=[CAIXA | {"grupo": "g1"}]))
    assert p.grupos[0].travado
    with pytest.raises(ValidationError, match="grupo que não existe"):
        Projeto.model_validate(projeto(elementos=[CAIXA | {"grupo": "g9"}]))
    with pytest.raises(ValidationError, match="mesmo id"):
        Projeto.model_validate(projeto(grupos=[grupo, grupo]))
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(grupos=[grupo | {"nome": "<script>"}]))


def test_porta_sem_dobradica_escolhida_fica_em_aberto():
    """Sem dob no JSON a porta fica sem número (a geometria põe as recomendadas pela altura)."""
    p = Projeto.model_validate(
        projeto(elementos=[CAIXA | {"n": 1, "cfgPortas": [{"lado": "esquerda"}]}])
    )
    assert p.elementos[0].config_portas[0].dobradicas is None


AMB = {"L": 3000, "P": 3200, "A": 2600}


def test_ambiente_aceita_o_pedido_do_cliente_e_os_tipos_novos():
    """O pedido do motor e os tipos sala_estar e lavabo passam no contrato."""
    pedido = {"cama": "king", "mesa": False, "tv": 65, "pessoas": 2, "bicama": False}
    for tipo in ("sala_estar", "lavabo"):
        p = Projeto.model_validate(projeto(amb={**AMB, "tipo": tipo, "pedido": pedido}))
        assert p.ambiente.tipo == tipo
        assert p.ambiente.pedido.cama == "king"


def test_pedido_livre_aceita_texto_itens_com_prioridade_e_largura_da_mesa():
    """O texto do cliente, os itens com prioridade e a largura da mesa passam no contrato."""
    pedido = {
        "texto": "Cama king, TV de 65 e uma poltrona de leitura perto da janela.",
        "itens": {"cama": "obrigatoria", "tv": "obrigatoria", "poltrona": "se_couber"},
        "cama": "king",
        "tv": 65,
        "mesa_largura": 1400,
    }
    p = Projeto.model_validate(projeto(amb={**AMB, "tipo": "quarto_casal", "pedido": pedido}))
    assert p.ambiente.pedido.itens["poltrona"] == "se_couber"
    assert p.ambiente.pedido.mesa_largura == 1400


def test_pedido_aceita_os_itens_padrao_que_o_cliente_tirou():
    """Cama, criados, guarda-roupa e TV podem sair do pedido (lista "sem")."""
    pedido = {"sem": ["tv", "criados", "guarda_roupa", "brincar"]}
    p = Projeto.model_validate(projeto(amb={**AMB, "tipo": "quarto_casal", "pedido": pedido}))
    assert p.ambiente.pedido.sem == {"tv", "criados", "guarda_roupa", "brincar"}


def test_pedido_da_cozinha_tira_os_itens_que_o_motor_monta():
    """Torre quente, despenseiro, lava-louças, lugar de comer e adega podem sair da cozinha."""
    sem = ["torre", "despensa", "lava_loucas", "comer", "personalidade"]
    p = Projeto.model_validate(projeto(amb={**AMB, "tipo": "cozinha", "pedido": {"sem": sem}}))
    assert p.ambiente.pedido.sem == set(sem)


def test_pedido_aceita_a_parede_de_tijolinho():
    """O tijolinho só entra quando o cliente pede: item do pedido no quarto e na cozinha."""
    for tipo in ("quarto_casal", "cozinha"):
        pedido = {"itens": {"tijolinho": "obrigatoria"}}
        p = Projeto.model_validate(projeto(amb={**AMB, "tipo": tipo, "pedido": pedido}))
        assert p.ambiente.pedido.itens == {"tijolinho": "obrigatoria"}


def test_pedido_aceita_a_prioridade_do_comodo():
    """A prioridade do cômodo (armazenamento, comodidade, minimalismo) entra no pedido."""
    p = Projeto.model_validate(
        projeto(amb={**AMB, "tipo": "cozinha", "pedido": {"prioridade": "armazenamento"}})
    )
    assert p.ambiente.pedido.prioridade == "armazenamento"


@pytest.mark.parametrize(
    "pedido",
    [
        {"prioridade": "luxo"},
        {"cama": "solteiro"},
        {"tv": 90},
        {"lugares": 3},
        {"outra": 1},
        {"pessoas": 9},
        {"itens": {"bicicleta": "obrigatoria"}},
        {"itens": {"poltrona": "talvez"}},
        {"texto": "<script>"},
        {"texto": "x" * 601},
        {"mesa_largura": 900},
        {"sem": ["bicicleta"]},
        {"sem": "tv"},
    ],
)
def test_pedido_fora_das_opcoes_e_recusado(pedido):
    """Resposta que não é uma das opções das perguntas não passa."""
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb={**AMB, "pedido": pedido}))


def aparelho(**o):
    """Item da casa mínimo para os testes de variantes."""
    return {"id": "e2", "tipo": "aparelho", "ap": "geladeira", "L": 700, "A": 1800, "P": 700} | o


def tampo(**o):
    """Tampo de pedra deitado mínimo para os testes de cooktop."""
    base = {"id": "e2", "tipo": "painel", "orient": "horizontal", "papel": "tampo", "mat": "pedra"}
    return base | {"pedra": "granito", "L": 1800, "A": 600, "P": 600, "e": 20} | o


def test_item_da_casa_guarda_acabamento_e_cupula():
    """Acabamento e cúpula escolhidos na biblioteca entram no projeto."""
    p = Projeto.model_validate(
        projeto(elementos=[CAIXA, aparelho(acab="inox-preto", cupula="globo")])
    )
    assert (p.elementos[1].acab, p.elementos[1].cupula) == ("inox-preto", "globo")


def test_fogao_de_cinco_bocas_e_cuba_gourmet():
    """Bocas do fogão e torneira gourmet da cuba entram no projeto."""
    itens = [aparelho(ap="fogao", bocas=5), aparelho(id="e3", ap="cuba", gourmet=True)]
    p = Projeto.model_validate(projeto(elementos=[CAIXA, *itens]))
    assert (p.elementos[1].bocas, p.elementos[2].gourmet) == (5, True)


@pytest.mark.parametrize(
    "mudanca", [{"acab": "ouro"}, {"cupula": "estrela"}, {"acab": "<b>"}, {"bocas": 6}]
)
def test_acabamento_ou_cupula_fora_da_lista_e_recusado(mudanca):
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[CAIXA, aparelho(**mudanca)]))


def test_cooktop_de_inducao_no_tampo():
    """Tampo com cooktop aceita indução; sem cooktop, indução é recusada."""
    p = Projeto.model_validate(projeto(elementos=[CAIXA, tampo(cooktop=4, inducao=True)]))
    assert p.elementos[1].inducao is True
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[CAIXA, tampo(inducao=True)]))


def test_vistas_do_render_no_projeto():
    """Vistas guardadas do render entram no projeto; nome com tag ou ponto torto é recusado."""
    vista = {"nome": "Da porta", "pos": [4200, 1600, 3800], "alvo": [2000, 900, 1500]}
    p = Projeto.model_validate(projeto(vistas=[vista]))
    assert p.vistas[0].nome == "Da porta"
    for ruim in ({"nome": "<b>"}, {"pos": [1, 2]}, {"alvo": [0, 0, 1e9]}):
        with pytest.raises(ValidationError):
            Projeto.model_validate(projeto(vistas=[vista | ruim]))
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(vistas=[vista] * 13))


def test_beliche_entra_como_aparelho_e_no_pedido():
    """O beliche (comprado pronto) é aparelho e o pedido do quarto infantil pode pedir um."""
    beliche = {"id": "e2", "tipo": "aparelho", "ap": "beliche", "L": 960, "A": 1650, "P": 1960}
    p = Projeto.model_validate(projeto(elementos=[CAIXA, beliche]))
    assert p.elementos[1].ap == "beliche"
    amb = {**AMB, "tipo": "quarto_infantil", "pedido": {"pessoas": 2, "beliche": True}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.beliche is True


def test_peca_da_bicama_guarda_o_sentido_e_se_esta_aberta():
    """A peça da bicama leva o sentido em que sai (1 ou -1) e se está puxada; outro é recusado."""
    peca = {
        "id": "e2",
        "tipo": "painel",
        "orient": "lateral",
        "L": 18,
        "A": 200,
        "P": 1800,
        "e": 18,
    }
    peca = {**peca, "bicama": -1, "aberta": True}
    p = Projeto.model_validate(projeto(elementos=[CAIXA, peca]))
    assert (p.elementos[1].bicama, p.elementos[1].aberta) == (-1, True)
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(elementos=[CAIXA, {**peca, "bicama": 2}]))


def test_peca_fechada_guarda_sem_vao():
    """Peça fechada (cama, criado atrás da cabeceira) leva semVao: o mapa dos vãos não monta."""
    peca = {"id": "e2", "tipo": "painel", "orient": "horizontal", "L": 900, "A": 25, "P": 150}
    peca = {**peca, "e": 25}
    p = Projeto.model_validate(projeto(elementos=[CAIXA, {**peca, "semVao": True}]))
    assert p.elementos[1].sem_vao is True
    assert p.model_dump(by_alias=True)["elementos"][1]["semVao"] is True
    assert Projeto.model_validate(projeto(elementos=[CAIXA, peca])).elementos[1].sem_vao is False


def test_formato_da_mesa_entra_no_pedido_e_formato_desconhecido_e_recusado():
    """O pedido do quarto pode fixar o formato da mesa; formato que não existe é recusado."""
    amb = {**AMB, "tipo": "quarto_solteiro", "pedido": {"pessoas": 1, "mesaFormato": "L"}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.mesa_formato == "L"
    ruim = {**AMB, "tipo": "quarto_solteiro", "pedido": {"mesaFormato": "redonda"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))


def test_formato_do_painel_da_tv_entra_no_pedido_e_desconhecido_e_recusado():
    """O pedido do quarto de casal pode fixar o formato da TV; outro valor é recusado."""
    amb = {**AMB, "tipo": "quarto_casal", "pedido": {"tvFormato": "torre"}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.tv_formato == "torre"
    ruim = {**AMB, "tipo": "quarto_casal", "pedido": {"tvFormato": "redonda"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))


def test_pedido_aceita_os_formatos_da_parede_da_tv_da_sala():
    """A sala pede estantes em ponte, de um lado só ou o rack corrido."""
    for formato in ("ponte", "lado", "baixa"):
        amb = {**AMB, "tipo": "sala", "pedido": {"tvFormato": formato}}
        assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.tv_formato == formato


def test_pedido_aceita_os_formatos_da_bancada_da_sala_e_recusa_outro_valor():
    """A bancada baixa da sala vira banco, L no canto, aparador, banco sob a janela ou corrida."""
    for formato in ("auto", "reta", "corrida", "banco", "canto", "janela", "aparador"):
        amb = {**AMB, "tipo": "sala", "pedido": {"bancadaFormato": formato}}
        assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.bancada_formato == formato
    ruim = {**AMB, "tipo": "sala", "pedido": {"bancadaFormato": "redonda"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))


def test_pedido_aceita_os_formatos_da_estante_e_dos_vinhos_da_sala():
    """A estante corre, leva nicho ou dobra o canto; os vinhos vão no armário ou no X."""
    certos = {
        "estanteFormato": ("auto", "reta", "inteira", "nicho", "canto"),
        "vinhosFormato": ("auto", "armario", "xis"),
    }
    for campo, formatos in certos.items():
        for formato in (*formatos, "redonda"):
            dados = projeto(amb={**AMB, "tipo": "sala_estar", "pedido": {campo: formato}})
            if formato == "redonda":
                with pytest.raises(ValidationError):
                    Projeto.model_validate(dados)
            else:
                pedido = Projeto.model_validate(dados).ambiente.pedido
                assert pedido.model_dump(by_alias=True)[campo] == formato


@pytest.mark.parametrize("angulo", [90, -90, 400])
def test_chapa_inclinada_recusa_angulo_fora_da_faixa(angulo):
    """Chapa a 90 graus é a chapa em pé: a inclinada vai até 85 para cada lado."""
    chapa = {"id": "e1", "tipo": "painel", "orient": "inclinada", "ang": angulo}
    with pytest.raises(ValidationError):
        Projeto.model_validate(
            projeto(elementos=[{**chapa, "L": 480, "A": 352, "P": 315, "e": 18}])
        )


def test_guarda_roupa_em_l_aceita_a_porta_do_canto_e_recusa_outro_valor():
    """O L entra no pedido e a porta do canto só pode ser igual às outras ou maior."""
    amb = {**AMB, "tipo": "quarto_casal", "pedido": {"guardaFormato": "L", "portaCanto": "maior"}}
    pedido = Projeto.model_validate(projeto(amb=amb)).ambiente.pedido
    assert (pedido.guarda_formato, pedido.porta_canto) == ("L", "maior")
    ruim = {**AMB, "tipo": "quarto_casal", "pedido": {"portaCanto": "enorme"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))


def test_formato_do_guarda_roupa_entra_no_pedido_e_desconhecido_e_recusado():
    """O pedido do quarto de casal pode fixar o formato do guarda-roupa; outro valor é recusado."""
    amb = {**AMB, "tipo": "quarto_casal", "pedido": {"guardaFormato": "abrir"}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.guarda_formato == "abrir"
    ruim = {**AMB, "tipo": "quarto_casal", "pedido": {"guardaFormato": "redonda"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))


@pytest.mark.parametrize("formato", ["integrada", "corrida", "compacta", "penteadeira"])
def test_formatos_da_escrivaninha_do_casal_entram_no_pedido(formato):
    """O pedido do quarto de casal aceita os formatos aprovados da escrivaninha."""
    amb = {**AMB, "tipo": "quarto_casal", "pedido": {"mesaFormato": formato}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.mesa_formato == formato


@pytest.mark.parametrize("formato", ["auto", "reta", "inteira", "comoda", "ponte", "nicho"])
def test_formatos_da_cabeceira_do_casal_entram_no_pedido(formato):
    """O pedido do quarto de casal aceita os formatos da cabeceira e recusa os que não existem."""
    amb = {**AMB, "tipo": "quarto_casal", "pedido": {"camaFormato": formato}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.cama_formato == formato
    ruim = {**AMB, "tipo": "quarto_casal", "pedido": {"camaFormato": "redonda"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))


def test_vaso_com_a_papeleira_junto_da_caixa_entra_no_projeto():
    """O banheiro gerado com a papeleira ao lado da caixa do vaso pode ser salvo."""
    vaso = {"id": "e2", "tipo": "aparelho", "ap": "vasobanho", "L": 380, "A": 780, "P": 650}
    p = Projeto.model_validate(
        projeto(elementos=[vaso | {"acessorios": "esq", "acessoriosJunto": True}])
    )
    assert p.elementos[0].acessorios_junto is True


@pytest.mark.parametrize("formato", ["reta", "inteira", "canto", "nichos"])
def test_formatos_da_cama_de_solteiro_entram_no_pedido(formato):
    """O pedido do quarto de solteiro aceita os formatos da parede da cama."""
    amb = {**AMB, "tipo": "quarto_solteiro", "pedido": {"camaFormato": formato}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.cama_formato == formato


@pytest.mark.parametrize("formato", ["reta", "inteira", "mesa", "abrir"])
def test_formatos_do_guarda_roupa_de_solteiro_entram_no_pedido(formato):
    """O pedido do quarto de solteiro aceita os formatos do guarda-roupa."""
    amb = {**AMB, "tipo": "quarto_solteiro", "pedido": {"guardaFormato": formato}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.guarda_formato == formato


@pytest.mark.parametrize("formato", ["auto", "reta", "torre", "prateleiras", "baixa"])
def test_formatos_da_estante_do_casal_entram_no_pedido(formato):
    """O pedido do quarto de casal aceita os formatos da estante ao lado da mesa."""
    amb = {**AMB, "tipo": "quarto_casal", "pedido": {"estanteFormato": formato}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.estante_formato == formato


@pytest.mark.parametrize("formato", ["reta", "banco", "torre", "baixa"])
def test_formatos_da_estante_de_brinquedos_entram_no_pedido(formato):
    """O pedido do quarto de solteiro aceita os formatos da estante e recusa outro valor."""
    amb = {**AMB, "tipo": "quarto_solteiro", "pedido": {"estanteFormato": formato}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.estante_formato == formato
    ruim = {**AMB, "tipo": "quarto_solteiro", "pedido": {"estanteFormato": "redonda"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))


@pytest.mark.parametrize("formato", ["reta", "ponte", "canto"])
def test_formatos_dos_altos_do_solteiro_entram_no_pedido(formato):
    """O pedido do quarto de solteiro aceita os formatos dos armários altos e recusa outro valor."""
    amb = {**AMB, "tipo": "quarto_solteiro", "pedido": {"altosFormato": formato}}
    assert Projeto.model_validate(projeto(amb=amb)).ambiente.pedido.altos_formato == formato
    ruim = {**AMB, "tipo": "quarto_solteiro", "pedido": {"altosFormato": "redonda"}}
    with pytest.raises(ValidationError):
        Projeto.model_validate(projeto(amb=ruim))
