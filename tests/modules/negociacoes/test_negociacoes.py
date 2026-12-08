from datetime import timedelta

from app.shared.datas import hoje

MENSAGEM = """Olá! Montei meu móvel no site da Real e quero um orçamento.
Código: CFG-7Q2K
Móvel: Cozinha · 3,00 m
Corpo: Freijó · Portas: Off-white
Puxador: Perfil preto · LED: Quente 3000K
Pedra: Travertino · Armário aéreo: sim"""


def _negociacao(client, headers, **extra):
    corpo = {
        "cliente": {"nome": "Ricardo Tavares", "telefone": "45999001122", "origem": "instagram"},
        "ambientes": "Área gourmet",
        "valor_estimado": "22400.00",
    }
    corpo |= extra
    r = client.post("/negociacoes", json=corpo, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def _mover(client, headers, negociacao, etapa, **extra):
    return client.post(
        f"/negociacoes/{negociacao['id']}/etapa", json={"etapa": etapa, **extra}, headers=headers
    )


def test_novo_possivel_cliente_cria_cliente_e_negociacao(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    assert n["etapa"] == "possivel_cliente"
    assert n["valor"] == "22400.00"
    assert n["interacoes"][0]["nota"] == "Negociação aberta"
    clientes = client.get("/clientes", headers=h).json()
    assert clientes["itens"][0]["situacao"] == "Em negociação"


def test_exige_cliente_existente_ou_novo(client, auth):
    r = client.post("/negociacoes", json={"ambientes": "Cozinha"}, headers=auth("vendas"))
    assert r.status_code == 422


def test_ganho_so_depois_da_proposta_enviada(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    assert _mover(client, h, n, "ganho").status_code == 409
    for etapa in ("medicao", "projeto_3d", "proposta_enviada"):
        assert _mover(client, h, n, etapa).status_code == 200
    r = _mover(client, h, n, "ganho")
    assert r.status_code == 200
    assert _mover(client, h, n, "medicao").status_code == 409
    assert client.get("/clientes", headers=h).json()["itens"][0]["situacao"] == "Venda fechada"


def test_perdido_exige_motivo(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    assert _mover(client, h, n, "perdido").status_code == 422
    r = _mover(client, h, n, "perdido", motivo="preco", detalhe="achou caro o tampo")
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["motivo_perda"] == "preco"
    assert corpo["interacoes"][0]["nota"] == "Perdido: preço (achou caro o tampo)"
    reaberta = _mover(client, h, n, "medicao").json()
    assert reaberta["motivo_perda"] is None


def test_vendedor_so_ve_as_proprias_negociacoes(client, auth, usuarios):
    minha = _negociacao(client, auth("vendas"))
    outro = auth("outro_vendedor")
    assert client.get(f"/negociacoes/{minha['id']}", headers=outro).status_code == 404
    assert _mover(client, outro, minha, "medicao").status_code == 404
    assert client.get("/negociacoes", headers=outro).json() == []
    gerente = auth("gerente")
    assert len(client.get("/negociacoes", headers=gerente).json()) == 1
    filtrado = client.get(
        f"/negociacoes?vendedor_id={usuarios['outro_vendedor'].id}", headers=gerente
    )
    assert filtrado.json() == []


def test_gerente_atribui_a_outro_vendedor(client, auth, usuarios):
    vendedor = usuarios["vendas"]
    n = _negociacao(client, auth("gerente"), vendedor_id=str(vendedor.id))
    assert n["vendedor"]["id"] == str(vendedor.id)
    assert client.get(f"/negociacoes/{n['id']}", headers=auth("vendas")).status_code == 200
    assert client.get(f"/clientes/{n['cliente_id']}", headers=auth("vendas")).status_code == 200


def test_vendedor_nao_atribui_a_outro(client, auth, usuarios):
    outro = usuarios["outro_vendedor"]
    n = _negociacao(client, auth("vendas"), vendedor_id=str(outro.id))
    assert n["vendedor"]["nome"] == "Juliana Rocha"


def test_marceneiro_nao_negocia(client, auth):
    assert client.get("/negociacoes", headers=auth("marceneiro")).status_code == 403


def test_contato_com_retorno_vira_etiqueta(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    contato = {"tipo": "whatsapp", "nota": "Mandou fotos do espaço", "proximo_retorno": None}
    contato["proximo_retorno"] = hoje().isoformat()
    r = client.post(f"/negociacoes/{n['id']}/interacoes", json=contato, headers=h)
    assert r.status_code == 201
    cartao = client.get("/negociacoes", headers=h).json()[0]
    assert cartao["proximo_retorno"] == hoje().isoformat()
    assert cartao["etiqueta"] == "retorno_hoje"


def test_retorno_no_passado_recusado(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    ontem = (hoje() - timedelta(days=1)).isoformat()
    contato = {"tipo": "ligacao", "nota": "Ligou", "proximo_retorno": ontem}
    r = client.post(f"/negociacoes/{n['id']}/interacoes", json=contato, headers=h)
    assert r.status_code == 422


def test_contato_tipo_etapa_recusado(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    r = client.post(
        f"/negociacoes/{n['id']}/interacoes", json={"tipo": "etapa", "nota": "x"}, headers=h
    )
    assert r.status_code == 422


def test_ler_mensagem_do_configurador(client, auth):
    r = client.post(
        "/negociacoes/configurador/ler", json={"mensagem": MENSAGEM}, headers=auth("vendas")
    )
    assert r.status_code == 200
    leitura = r.json()
    assert leitura["codigo"] == "CFG-7Q2K"
    assert leitura["movel"] == "Cozinha · 3,00 m"
    assert "Corpo: Freijó" in leitura["itens"]
    assert "Armário aéreo: sim" in leitura["itens"]
    assert leitura["negociacao_id"] is None


def test_mensagem_sem_codigo(client, auth):
    r = client.post(
        "/negociacoes/configurador/ler",
        json={"mensagem": "Oi, quero um orçamento"},
        headers=auth("vendas"),
    )
    assert r.status_code == 422


def test_pedido_do_configurador_cria_e_nao_duplica(client, auth):
    h = auth("vendas")
    corpo = {"mensagem": MENSAGEM, "nome": "Patrícia Moraes", "telefone": "(45) 99821-4410"}
    r = client.post("/negociacoes/configurador", json=corpo, headers=h)
    assert r.status_code == 201, r.text
    n = r.json()
    assert n["codigo_configurador"] == "CFG-7Q2K"
    assert n["origem"] == "configurador"
    assert n["ambientes"] == "Cozinha · 3,00 m"
    assert n["interacoes"][0]["nota"] == "Chegou pelo configurador 3D (CFG-7Q2K)"
    de_novo = client.post("/negociacoes/configurador", json=corpo, headers=h)
    assert de_novo.status_code == 409
    assert de_novo.json()["detail"]["negociacao_id"] == n["id"]
    leitura = client.post("/negociacoes/configurador/ler", json={"mensagem": MENSAGEM}, headers=h)
    assert leitura.json()["negociacao_id"] == n["id"]


def test_configurador_reaproveita_cliente_do_mesmo_telefone(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    corpo = {"mensagem": MENSAGEM, "nome": "Outro nome", "telefone": "45999001122"}
    importada = client.post("/negociacoes/configurador", json=corpo, headers=h).json()
    assert importada["cliente_id"] == n["cliente_id"]
    assert client.get("/clientes", headers=h).json()["total"] == 1


def test_historico_do_cliente_junta_negociacoes(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    _mover(client, h, n, "medicao")
    eventos = client.get(f"/clientes/{n['cliente_id']}/historico", headers=h).json()
    textos = [e["texto"] for e in eventos]
    assert textos[0] == "Possível cliente → Medição"
    assert textos[-1] == "Cliente cadastrado"


def test_um_possivel_cliente_atravessa_o_funil(client, auth):
    h = auth("vendas")
    corpo = {"mensagem": MENSAGEM, "nome": "Patrícia Moraes", "telefone": "45998214410"}
    n = client.post("/negociacoes/configurador", json=corpo, headers=h).json()
    for etapa in ("medicao", "projeto_3d", "proposta_enviada"):
        n = _mover(client, h, n, etapa).json()
    assert n["etapa"] == "proposta_enviada"
    assert [i["tipo"] for i in n["interacoes"]] == ["etapa", "etapa", "etapa", "sistema"]


def test_ultimo_contato_conta_so_contato_registrado(client, auth):
    h = auth("vendas")
    n = _negociacao(client, h)
    _mover(client, h, n, "medicao")
    assert client.get("/clientes", headers=h).json()["itens"][0]["ultimo_contato"] is None
    contato = {"tipo": "visita", "nota": "Mediu a cozinha"}
    client.post(f"/negociacoes/{n['id']}/interacoes", json=contato, headers=h)
    assert (
        client.get("/clientes", headers=h).json()["itens"][0]["ultimo_contato"]
        == hoje().isoformat()
    )


def test_vistas_do_funil_separam_andamento_ganhas_e_perdidas(client, auth):
    h = auth("vendas")
    aberta = _negociacao(client, h)
    perdida = _negociacao(client, h, cliente_id=aberta["cliente_id"], cliente=None)
    _mover(client, h, perdida, "perdido", motivo="preco")

    def ids(vista):
        return [c["id"] for c in client.get(f"/negociacoes?vista={vista}", headers=h).json()]

    assert ids("andamento") == [aberta["id"]]
    assert ids("perdidas") == [perdida["id"]]
    assert ids("ganhas") == []
    cartao = client.get("/negociacoes?vista=andamento", headers=h).json()[0]
    assert cartao["etapa_desde"] is not None
    assert client.get("/negociacoes?vista=todas", headers=h).status_code == 422
