from app.modules.auditoria.models import RegistroAuditoria

CPF = "529.982.247-25"


def _novo(client, headers, **extra):
    corpo = {"nome": "Ana Paula Ribeiro", "telefone": "(45) 99812-3301", "origem": "indicacao"}
    corpo |= extra
    r = client.post("/clientes", json=corpo, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_cadastro_guarda_digitos_e_mascara_cpf(client, auth):
    h = auth("vendas")
    cliente = _novo(client, h, documento=CPF)
    assert cliente["telefone"] == "(45) 99812-3301"
    assert cliente["documento_mascarado"] == "***.982.***-25"
    assert "documento" not in cliente
    assert cliente["situacao"] == "Sem negociação"


def test_cpf_invalido_recusado(client, auth):
    r = client.post(
        "/clientes",
        json={"nome": "X Y", "telefone": "45998123301", "origem": "google", "documento": "111"},
        headers=auth("vendas"),
    )
    assert r.status_code == 422


def test_ver_dados_pessoais_fica_na_auditoria(client, auth, sessao):
    h = auth("vendas")
    endereco = {
        "cep": "85851-000",
        "logradouro": "Rua Almirante Barroso",
        "numero": "120",
        "bairro": "Centro",
        "cidade": "Foz do Iguaçu",
        "uf": "PR",
    }
    cliente = _novo(client, h, documento=CPF, endereco=endereco)
    assert cliente["bairro"] == "Centro"
    r = client.get(f"/clientes/{cliente['id']}/dados-pessoais", headers=h)
    assert r.status_code == 200
    assert r.json()["documento"] == CPF
    assert r.json()["enderecos"][0]["logradouro"] == "Rua Almirante Barroso"
    vistos = [
        x
        for x in sessao.query(RegistroAuditoria).all()
        if x.acao == "ver_dados_pessoais" and str(x.entidade_id) == cliente["id"]
    ]
    assert len(vistos) == 1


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
