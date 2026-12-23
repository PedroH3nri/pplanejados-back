"""Fornecedores: CNPJ único, categorias que vendem, serviço sob medida e produtos vinculados."""

from tests.modules.catalogo.test_catalogo import _categoria, _produto

CNPJ = "11.222.333/0001-81"


def _fornecedor(client, h, **extra):
    corpo = {
        "razao_social": "Chapas Oeste Ltda",
        "nome_fantasia": "Chapas Oeste",
        "cnpj": CNPJ,
        "categorias": ["chapas"],
        **extra,
    }
    return client.post("/fornecedores", json=corpo, headers=h)


def test_cadastra_e_vincula_produto(client, auth):
    h = auth("marceneiro")
    cat = _categoria(client, h)
    r = _fornecedor(client, h)
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["cnpj"] == "11222333000181" and f["cadastro_incompleto"] is False
    p = _produto(client, h, cat).json()
    url = f"/fornecedores/{f['id']}/produtos"
    r = client.post(url, json={"produto_id": p["id"], "codigo": "OE-18"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["produtos"][0]["codigo"] == "OE-18"
    lista = client.get("/fornecedores", params={"produto_id": p["id"]}, headers=h).json()
    assert lista["total"] == 1
    hist = client.get(f"/fornecedores/{f['id']}/historico", headers=h).json()
    assert {e["acao"] for e in hist} == {"criar", "vincular_produto"}


def test_produto_exige_categoria_mas_servico_nao(client, auth):
    h = auth("gerente")
    _categoria(client, h)
    assert _fornecedor(client, h, categorias=[]).status_code == 422
    assert _fornecedor(client, h, categorias=["inexistente"]).status_code == 422
    r = _fornecedor(client, h, categorias=[], servico=True, nome_fantasia="Marmoraria Pedra Boa")
    assert r.status_code == 201, r.text
    assert r.json()["servico"] is True and r.json()["cadastro_incompleto"] is False
    corpo = {"servico": False}
    r = client.patch(f"/fornecedores/{r.json()['id']}", json=corpo, headers=h)
    assert r.status_code == 422


def test_cnpj_unico_e_cadastro_rapido(client, auth):
    h = auth("gerente")
    _categoria(client, h)
    assert _fornecedor(client, h).status_code == 201
    assert _fornecedor(client, h).status_code == 409
    corpo = {"cnpj": "11.444.777/0001-61", "nome_fantasia": "Ferragens Sul"}
    r = client.post("/fornecedores/rapido", json=corpo, headers=h)
    assert r.status_code == 201 and r.json()["cadastro_incompleto"] is True


def test_vendas_so_le(client, auth):
    _categoria(client, auth("gerente"))
    f = _fornecedor(client, auth("gerente")).json()
    h = auth("vendas")
    assert client.get("/fornecedores", headers=h).status_code == 200
    assert client.get(f"/fornecedores/{f['id']}", headers=h).status_code == 200
    r = client.patch(f"/fornecedores/{f['id']}", json={"contato": "Ana"}, headers=h)
    assert r.status_code == 403
