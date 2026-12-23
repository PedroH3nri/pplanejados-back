"""Categorias, produtos e a herança do fiscal da categoria campo a campo."""

CHAPAS = {
    "nome": "Chapas",
    "unidade": "ch",
    "perda_percentual": "15",
    "ncm": "4411.14.00",
    "cfop": "5101",
    "icms_cst": "101",
}


def _categoria(client, h, **extra):
    r = client.post("/catalogo/categorias", json={**CHAPAS, **extra}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _produto(client, h, categoria, **extra):
    corpo = {
        "codigo": "ch-18btx",
        "nome": "MDF 18 mm Branco TX",
        "categoria_id": categoria["id"],
        "unidade": "ch",
        "chapa_largura": 2750,
        "chapa_altura": 1850,
        **extra,
    }
    return client.post("/catalogo/produtos", json=corpo, headers=h)


def test_produto_herda_fiscal_e_perda_da_categoria(client, auth):
    h = auth("marceneiro")
    cat = _categoria(client, h)
    assert cat["chave"] == "chapas" and cat["ncm"] == "44111400"
    r = _produto(client, h, cat)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["codigo"] == "CH-18BTX"
    assert p["ncm"] == "44111400" and p["icms_cst"] == "101" and p["cfop"] == "5101"
    assert p["perda_percentual"] == "15.00"
    assert p["unidade_tributavel"] == "UN"
    assert p["campos_proprios"] == []
    assert p["fiscal_completo"] is True


def test_categoria_propaga_fiscal_e_preserva_campo_proprio(client, auth):
    h = auth("gerente")
    cat = _categoria(client, h)
    herda = _produto(client, h, cat).json()
    proprio = _produto(client, h, cat, codigo="CH-03HDF", nome="HDF 3 mm", ncm="4411.12.00").json()
    assert proprio["campos_proprios"] == ["ncm"]

    r = client.patch(
        f"/catalogo/categorias/{cat['id']}", json={"ncm": "44111300", "cfop": "5102"}, headers=h
    )
    assert r.status_code == 200, r.text
    assert r.json()["atualizados"] == 2 and r.json()["mantidos"] == 1

    herda = client.get(f"/catalogo/produtos/{herda['id']}", headers=h).json()
    proprio = client.get(f"/catalogo/produtos/{proprio['id']}", headers=h).json()
    assert herda["ncm"] == "44111300" and herda["cfop"] == "5102"
    assert proprio["ncm"] == "44111200" and proprio["cfop"] == "5102"


def test_chapa_precisa_de_tamanho(client, auth):
    h = auth("gerente")
    cat = _categoria(client, h)
    r = _produto(client, h, cat, chapa_largura=None, chapa_altura=None)
    assert r.status_code == 422
    p = _produto(client, h, cat).json()
    r = client.patch(f"/catalogo/produtos/{p['id']}", json={"chapa_altura": None}, headers=h)
    assert r.status_code == 422


def test_codigo_e_nome_unicos(client, auth):
    h = auth("gerente")
    cat = _categoria(client, h)
    assert _produto(client, h, cat).status_code == 201
    assert _produto(client, h, cat, nome="Outro nome").status_code == 409
    assert _produto(client, h, cat, codigo="OUTRO", nome="mdf 18 MM branco tx").status_code == 409
    assert client.post("/catalogo/categorias", json=CHAPAS, headers=h).status_code == 409


def test_cadastro_rapido_fica_incompleto(client, auth):
    h = auth("gerente")
    cat = _categoria(client, h)
    corpo = {"codigo": "CH-18FRE", "nome": "MDF 18 Freijó", "categoria_id": cat["id"]}
    p = client.post("/catalogo/produtos/rapido", json=corpo, headers=h).json()
    assert p["cadastro_incompleto"] is True and p["unidade"] == "ch" and p["ncm"] == "44111400"
    corpo = {"chapa_largura": 2750, "chapa_altura": 1850}
    p = client.patch(f"/catalogo/produtos/{p['id']}", json=corpo, headers=h).json()
    assert p["cadastro_incompleto"] is False


def test_vendas_so_le_o_inventario(client, auth):
    cat = _categoria(client, auth("gerente"))
    h = auth("vendas")
    assert client.get("/catalogo/categorias", headers=h).status_code == 200
    assert client.get("/catalogo/produtos", headers=h).status_code == 200
    assert _produto(client, h, cat).status_code == 403
    r = client.patch(f"/catalogo/categorias/{cat['id']}", json={"nome": "X1"}, headers=h)
    assert r.status_code == 403


def test_lista_paginada_com_busca(client, auth):
    h = auth("gerente")
    cat = _categoria(client, h)
    for n in range(12):
        _produto(client, h, cat, codigo=f"CH-{n:02}", nome=f"Chapa {n:02}")
    r = client.get("/catalogo/produtos", headers=h).json()
    assert r["total"] == 12 and len(r["itens"]) == 10
    r = client.get("/catalogo/produtos", params={"busca": "ch-11"}, headers=h).json()
    assert [p["codigo"] for p in r["itens"]] == ["CH-11"]


def test_foto_do_produto(client, auth):
    h = auth("gerente")
    p = _produto(client, h, _categoria(client, h)).json()
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00"
        b"\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    arquivo = {"foto": ("chapa.png", png, "image/png")}
    r = client.put(f"/catalogo/produtos/{p['id']}/foto", files=arquivo, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["tem_foto"] is True
    r = client.get(f"/catalogo/produtos/{p['id']}/foto", headers=h)
    assert r.status_code == 200 and r.headers["x-content-type-options"] == "nosniff"
    falsa = {"foto": ("x.png", b"<script>", "image/png")}
    r = client.put(f"/catalogo/produtos/{p['id']}/foto", files=falsa, headers=h)
    assert r.status_code == 422
