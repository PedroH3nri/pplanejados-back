"""Notas de compra com custo médio e frete rateado, estorno, ajustes e saldo nunca negativo."""

from decimal import Decimal

from app.shared.datas import hoje
from tests.modules.catalogo.test_catalogo import _categoria, _produto
from tests.modules.fornecedores.test_fornecedores import _fornecedor


def _base(client, h):
    cat = _categoria(client, h)
    forn = _fornecedor(client, h).json()
    chapa = _produto(client, h, cat, estoque_minimo="4").json()
    fundo = _produto(client, h, cat, codigo="CH-03HDF", nome="HDF 3 mm").json()
    return forn, chapa, fundo


def _nota(client, h, forn, itens, numero=18552, **extra):
    corpo = {
        "fornecedor_id": forn["id"],
        "numero": numero,
        "emissao": hoje().isoformat(),
        "itens": itens,
        **extra,
    }
    return client.post("/estoque/notas", json=corpo, headers=h)


def _produto_atual(client, h, produto):
    return client.get(f"/catalogo/produtos/{produto['id']}", headers=h).json()


def test_nota_rateia_frete_e_recalcula_custo_medio(client, auth):
    h = auth("marceneiro")
    forn, chapa, fundo = _base(client, h)
    itens = [
        {"produto_id": chapa["id"], "quantidade": "6", "custo_unitario": "300"},
        {"produto_id": fundo["id"], "quantidade": "10", "custo_unitario": "20"},
    ]
    r = _nota(client, h, forn, itens, frete="100")
    assert r.status_code == 201, r.text
    nota = r.json()
    assert nota["total_produtos"] == "2000.00" and nota["total"] == "2100.00"
    assert [i["frete_rateado"] for i in nota["itens"]] == ["90.00", "10.00"]
    p = _produto_atual(client, h, chapa)
    assert p["saldo"] == "6.00" and Decimal(p["custo_medio"]) == Decimal("315")

    itens = [{"produto_id": chapa["id"], "quantidade": "4", "custo_unitario": "340"}]
    assert _nota(client, h, forn, itens, numero=18553).status_code == 201
    p = _produto_atual(client, h, chapa)
    assert p["saldo"] == "10.00" and Decimal(p["custo_medio"]) == Decimal("325")

    movs = client.get("/estoque/movimentos", params={"produto_id": chapa["id"]}, headers=h)
    assert movs.json()["total"] == 2
    assert movs.json()["itens"][0]["referencia"] == "NF 18553"


def test_estorno_devolve_saldo_e_custo(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    primeira = [{"produto_id": chapa["id"], "quantidade": "5", "custo_unitario": "300"}]
    _nota(client, h, forn, primeira)
    segunda = [{"produto_id": chapa["id"], "quantidade": "5", "custo_unitario": "400"}]
    nota = _nota(client, h, forn, segunda, numero=2).json()
    url = f"/estoque/notas/{nota['id']}/estorno"
    r = client.post(url, json={"motivo": "Nota lançada em dobro"}, headers=h)
    assert r.status_code == 200, r.text
    p = _produto_atual(client, h, chapa)
    assert p["saldo"] == "5.00" and Decimal(p["custo_medio"]) == Decimal("300")
    assert client.post(url, json={"motivo": "De novo"}, headers=h).status_code == 422


def test_estorno_bloqueado_se_material_ja_saiu(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    itens = [{"produto_id": chapa["id"], "quantidade": "5", "custo_unitario": "300"}]
    nota = _nota(client, h, forn, itens).json()
    corpo = {"produto_id": chapa["id"], "quantidade": "-2", "motivo": "Chapa avariada"}
    assert client.post("/estoque/ajustes", json=corpo, headers=h).status_code == 201
    r = client.post(f"/estoque/notas/{nota['id']}/estorno", json={"motivo": "Erro"}, headers=h)
    assert r.status_code == 422


def test_saldo_nunca_negativo(client, auth):
    h = auth("gerente")
    _, chapa, _ = _base(client, h)
    corpo = {"produto_id": chapa["id"], "quantidade": "-1", "motivo": "Contagem"}
    assert client.post("/estoque/ajustes", json=corpo, headers=h).status_code == 409
    corpo["quantidade"] = "3"
    r = client.post("/estoque/ajustes", json=corpo, headers=h)
    assert r.status_code == 201 and r.json()["saldo_depois"] == "3.00"
    corpo["quantidade"] = "-4"
    assert client.post("/estoque/ajustes", json=corpo, headers=h).status_code == 409
    assert _produto_atual(client, h, chapa)["saldo"] == "3.00"
    corpo["quantidade"] = "0"
    assert client.post("/estoque/ajustes", json=corpo, headers=h).status_code == 422


def test_nota_duplicada_e_emissao_futura(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    itens = [{"produto_id": chapa["id"], "quantidade": "1", "custo_unitario": "300"}]
    assert _nota(client, h, forn, itens).status_code == 201
    assert _nota(client, h, forn, itens).status_code == 409
    futura = hoje().replace(year=hoje().year + 1).isoformat()
    assert _nota(client, h, forn, itens, numero=9, emissao=futura).status_code == 422


def test_resumo_e_fornecedores_do_produto(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    itens = [{"produto_id": chapa["id"], "quantidade": "2", "custo_unitario": "300"}]
    _nota(client, h, forn, itens)
    r = client.get("/estoque/resumo", headers=h).json()
    assert r["produtos_com_saldo"] == 1 and r["abaixo_do_minimo"] == 1
    assert r["valor_em_estoque"] == "600.00"
    lista = client.get(f"/estoque/produtos/{chapa['id']}/fornecedores", headers=h).json()
    assert lista[0]["nome_fantasia"] == "Chapas Oeste" and lista[0]["notas"] == 1


def test_vendas_so_le_o_estoque(client, auth):
    _, chapa, _ = _base(client, auth("gerente"))
    h = auth("vendas")
    assert client.get("/estoque/movimentos", headers=h).status_code == 200
    assert client.get("/estoque/notas", headers=h).status_code == 200
    corpo = {"produto_id": chapa["id"], "quantidade": "1", "motivo": "Contagem"}
    assert client.post("/estoque/ajustes", json=corpo, headers=h).status_code == 403


def test_chapas_livres_para_o_plano_de_corte(client, auth):
    h = auth("gerente")
    forn, chapa, fundo = _base(client, h)
    corpo = {"material_chapa": "mdf", "espessura": "18"}
    client.patch(f"/catalogo/produtos/{chapa['id']}", json=corpo, headers=h)
    r = client.patch(
        f"/catalogo/produtos/{fundo['id']}", json={"textura_id": "nao-existe"}, headers=h
    )
    assert r.status_code == 422
    sem_saldo = client.get("/estoque/chapas", headers=h).json()
    assert [(c["mat"], c["L"], c["A"], c["qtd"]) for c in sem_saldo] == [("mdf", 2750.0, 1850.0, 0)]
    itens = [{"produto_id": chapa["id"], "quantidade": "3", "custo_unitario": "300"}]
    _nota(client, h, forn, itens)
    chapas = client.get("/estoque/chapas", headers=auth("vendas")).json()
    assert chapas == [
        {
            "id": f"p{chapa['id'].replace('-', '')}",
            "tipo": "chapa",
            "mat": "mdf",
            "esp": 18.0,
            "tex": "padrao",
            "L": 2750.0,
            "A": 1850.0,
            "qtd": 3,
            "local": "CH-18BTX",
        }
    ]


def test_textura_do_padrao_do_montador(client, auth):
    h = auth("gerente")
    _, chapa, _ = _base(client, h)
    r = client.patch(
        f"/catalogo/produtos/{chapa['id']}", json={"textura_id": "branco-tx"}, headers=h
    )
    assert r.status_code == 200 and r.json()["textura_id"] == "branco-tx"
