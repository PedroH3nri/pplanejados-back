"""Pedidos de compra (situação pelas notas) e sugestões por fornecedor."""

from datetime import timedelta

from app.shared.datas import hoje
from tests.modules.estoque.test_estoque import _base, _nota


def _pedido(client, h, forn, itens, **extra):
    corpo = {
        "fornecedor_id": forn["id"],
        "entrega_prevista": (hoje() + timedelta(days=3)).isoformat(),
        "itens": itens,
        **extra,
    }
    return client.post("/compras/pedidos", json=corpo, headers=h)


def test_pedido_parcial_e_recebido_pelas_notas(client, auth):
    h = auth("marceneiro")
    forn, chapa, _ = _base(client, h)
    r = _pedido(client, h, forn, [{"produto_id": chapa["id"], "quantidade": "8"}])
    assert r.status_code == 201, r.text
    pedido = r.json()
    assert pedido["codigo"] == f"PC-{hoje().year}-001" and pedido["situacao"] == "aguardando"

    itens = [{"produto_id": chapa["id"], "quantidade": "5", "custo_unitario": "300"}]
    _nota(client, h, forn, itens, pedido_compra_id=pedido["id"])
    pedido = client.get(f"/compras/pedidos/{pedido['id']}", headers=h).json()
    assert pedido["situacao"] == "parcial" and pedido["itens"][0]["recebido"] == "5.00"

    itens[0]["quantidade"] = "3"
    _nota(client, h, forn, itens, numero=2, pedido_compra_id=pedido["id"])
    pedido = client.get(f"/compras/pedidos/{pedido['id']}", headers=h).json()
    assert pedido["situacao"] == "recebido"
    r = client.post(
        f"/compras/pedidos/{pedido['id']}/encerramento", json={"motivo": "x"}, headers=h
    )
    assert r.status_code == 422


def test_atrasado_remarcado_e_cancelado(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    ontem = hoje() - timedelta(days=1)
    pedido = _pedido(
        client,
        h,
        forn,
        [{"produto_id": chapa["id"], "quantidade": "2"}],
        pedido_em=(hoje() - timedelta(days=5)).isoformat(),
        entrega_prevista=ontem.isoformat(),
    ).json()
    assert pedido["situacao"] == "atrasado"
    assert client.get("/compras/resumo", headers=h).json()["atrasados"] == 1
    url = f"/compras/pedidos/{pedido['id']}"
    nova = {"entrega_prevista": (hoje() + timedelta(days=2)).isoformat(), "motivo": "Sem frete"}
    assert client.post(f"{url}/entrega", json=nova, headers=h).json()["situacao"] == "aguardando"
    r = client.post(f"{url}/encerramento", json={"motivo": "Desistimos"}, headers=h)
    assert r.json()["situacao"] == "cancelado"
    lista = client.get("/compras/pedidos", params={"situacao": "cancelado"}, headers=h).json()
    assert lista["total"] == 1


def test_sugestao_desconta_o_que_esta_a_caminho(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    client.patch(f"/fornecedores/{forn['id']}", json={"pedido_minimo": "1500"}, headers=h)
    itens = [{"produto_id": chapa["id"], "quantidade": "1", "custo_unitario": "300"}]
    _nota(client, h, forn, itens)

    grupos = client.get("/compras/sugestoes", headers=h).json()
    assert len(grupos) == 1 and grupos[0]["fornecedor"]["nome_fantasia"] == "Chapas Oeste"
    item = grupos[0]["itens"][0]
    assert item["livre"] == "1.00" and item["sugerido"] == "7"
    assert grupos[0]["total_estimado"] == "2100.00" and grupos[0]["falta_para_minimo"] == "0.00"

    _pedido(client, h, forn, [{"produto_id": chapa["id"], "quantidade": "2"}])
    item = client.get("/compras/sugestoes", headers=h).json()[0]["itens"][0]
    assert item["a_caminho"] == "2.00" and item["sugerido"] == "5"
    assert item["pedidos_a_caminho"] == [f"PC-{hoje().year}-001"]

    _pedido(client, h, forn, [{"produto_id": chapa["id"], "quantidade": "5"}])
    item = client.get("/compras/sugestoes", headers=h).json()[0]["itens"][0]
    assert item["sugerido"] == "0"


def test_compras_por_fornecedor(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    itens = [{"produto_id": chapa["id"], "quantidade": "2", "custo_unitario": "300"}]
    _nota(client, h, forn, itens, frete="50")
    _pedido(client, h, forn, [{"produto_id": chapa["id"], "quantidade": "2"}])
    linha = client.get("/compras/fornecedores", headers=h).json()[0]
    assert linha["comprado_no_ano"] == "650.00" and linha["ultima_nota"] == 18552
    assert linha["pedidos_abertos"] == 1


def test_produto_repetido_e_permissao(client, auth):
    h = auth("gerente")
    forn, chapa, _ = _base(client, h)
    item = {"produto_id": chapa["id"], "quantidade": "1"}
    assert _pedido(client, h, forn, [item, item]).status_code == 422
    assert _pedido(client, auth("vendas"), forn, [item]).status_code == 403
    assert client.get("/compras/sugestoes", headers=auth("vendas")).status_code == 200
