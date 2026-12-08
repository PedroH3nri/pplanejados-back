from app.modules.auditoria.models import RegistroAuditoria

CPF = "529.982.247-25"


def _novo(client, headers, **extra):
    corpo = {"nome": "Ana Paula Ribeiro", "telefone": "(45) 99812-3301", "origem": "indicacao"}
    corpo |= extra
    r = client.post("/clientes", json=corpo, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_cadastro_guarda_digitos_e_mostra_cpf_completo(client, auth):
    h = auth("vendas")
    cliente = _novo(client, h, documento=CPF)
    assert cliente["telefone"] == "(45) 99812-3301"
    assert cliente["documento"] == CPF
    assert cliente["situacao"] == "Sem negociação"
    assert cliente["enderecos"] == []
    assert cliente["negociacoes"] == []


def test_cpf_invalido_recusado(client, auth):
    r = client.post(
        "/clientes",
        json={"nome": "X Y", "telefone": "45998123301", "origem": "google", "documento": "111"},
        headers=auth("vendas"),
    )
    assert r.status_code == 422


ENDERECO = {
    "cep": "85851-000",
    "logradouro": "Rua Almirante Barroso",
    "numero": "120",
    "bairro": "Centro",
    "cidade": "Foz do Iguaçu",
    "uf": "PR",
}


def test_ficha_traz_enderecos_e_negociacoes(client, auth):
    h = auth("vendas")
    cliente = _novo(client, h, documento=CPF, endereco=ENDERECO)
    assert cliente["bairro"] == "Centro"
    corpo = {"cliente_id": cliente["id"], "ambientes": "Cozinha", "valor_estimado": "28400.00"}
    assert client.post("/negociacoes", json=corpo, headers=h).status_code == 201
    ficha = client.get(f"/clientes/{cliente['id']}", headers=h).json()
    assert ficha["enderecos"][0]["logradouro"] == "Rua Almirante Barroso"
    assert ficha["negociacoes"][0]["ambientes"] == "Cozinha"
    assert ficha["negociacoes"][0]["etapa"] == "possivel_cliente"


def test_editar_e_remover_endereco_fica_na_auditoria(client, auth, sessao):
    h = auth("vendas")
    cliente = _novo(client, h, endereco=ENDERECO)
    endereco = client.get(f"/clientes/{cliente['id']}", headers=h).json()["enderecos"][0]
    url = f"/clientes/{cliente['id']}/enderecos/{endereco['id']}"
    r = client.patch(url, json={"numero": "130", "apelido": "Casa nova"}, headers=h)
    assert r.status_code == 200
    assert (r.json()["numero"], r.json()["apelido"]) == ("130", "Casa nova")
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(f"/clientes/{cliente['id']}", headers=h).json()["enderecos"] == []
    assert client.patch(url, json={"numero": "1"}, headers=h).status_code == 404
    acoes = {
        x.acao
        for x in sessao.query(RegistroAuditoria).all()
        if str(x.entidade_id) == endereco["id"]
    }
    assert {"alterar", "remover"} <= acoes


def test_endereco_de_outro_vendedor_nao_muda(client, auth):
    cliente = _novo(client, auth("vendas"), endereco=ENDERECO)
    endereco = client.get(f"/clientes/{cliente['id']}", headers=auth("vendas")).json()["enderecos"][
        0
    ]
    url = f"/clientes/{cliente['id']}/enderecos/{endereco['id']}"
    assert client.delete(url, headers=auth("outro_vendedor")).status_code == 404
    assert client.delete(url, headers=auth("marceneiro")).status_code == 403


def test_consentimento_marca_e_limpa(client, auth):
    h = auth("vendas")
    cliente = _novo(client, h)
    url = f"/clientes/{cliente['id']}"
    assert client.patch(url, json={"consentimento_contato": True}, headers=h).json()[
        "consentimento_contato_em"
    ]
    r = client.patch(url, json={"consentimento_contato": False}, headers=h)
    assert r.json()["consentimento_contato_em"] is None


def test_filtros_tipo_e_situacao(client, auth):
    h = auth("gerente")
    pf = _novo(client, h)
    _novo(client, h, nome="Construtora Iguaçu", tipo="PJ", telefone="4530251180")
    corpo = {"cliente_id": pf["id"], "ambientes": "Sala"}
    assert client.post("/negociacoes", json=corpo, headers=h).status_code == 201

    def nomes(**params):
        return [
            c["nome"] for c in client.get("/clientes", params=params, headers=h).json()["itens"]
        ]

    assert nomes(tipo="PJ") == ["Construtora Iguaçu"]
    assert nomes(situacao="em_negociacao") == ["Ana Paula Ribeiro"]
    assert nomes(situacao="sem_negociacao") == ["Construtora Iguaçu"]
    assert nomes(situacao="venda_fechada") == []
    assert nomes(situacao="negociacao_perdida") == []


def test_vendedor_so_ve_os_proprios_clientes(client, auth):
    meu = _novo(client, auth("vendas"))
    outro = auth("outro_vendedor")
    assert client.get(f"/clientes/{meu['id']}", headers=outro).status_code == 404
    assert client.get("/clientes", headers=outro).json()["total"] == 0
    assert client.get("/clientes", headers=auth("gerente")).json()["total"] == 1


def test_marceneiro_nao_ve_clientes(client, auth):
    assert client.get("/clientes", headers=auth("marceneiro")).status_code == 403


def test_documento_duplicado_responde_409(client, auth):
    h = auth("gerente")
    _novo(client, h, documento=CPF)
    r = client.post(
        "/clientes",
        json={"nome": "Outra", "telefone": "45999990000", "origem": "loja", "documento": CPF},
        headers=h,
    )
    assert r.status_code == 409


def test_busca_por_nome_e_telefone(client, auth):
    h = auth("gerente")
    _novo(client, h)
    _novo(client, h, nome="Carlos Menezes", telefone="45988887777")
    assert client.get("/clientes?busca=carlos", headers=h).json()["total"] == 1
    assert client.get("/clientes?busca=8887", headers=h).json()["total"] == 1


def test_lista_pagina_de_10(client, auth):
    h = auth("gerente")
    for i in range(12):
        _novo(client, h, nome=f"Cliente {i:02}", telefone=f"459990000{i:02}")
    pagina = client.get("/clientes", headers=h).json()
    assert pagina["total"] == 12
    assert len(pagina["itens"]) == 10
