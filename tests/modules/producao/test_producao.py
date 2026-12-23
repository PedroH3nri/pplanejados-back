"""Fábrica: enviar a venda para a marcenaria, reservar, dar baixa, retalhos e marmoraria."""

from app.shared.datas import hoje
from tests.modules.estoque.test_estoque import _base, _nota, _produto_atual
from tests.modules.orcamentos.test_moveis import CAIXA, _comodo
from tests.modules.orcamentos.test_orcamentos import _orcamento

TAMPO = {"id": "e2", "tipo": "painel", "x": 0, "y": 700, "L": 800, "A": 600, "P": 350, "e": 20,
         "orient": "horizontal", "mat": "pedra", "pedra": "sao-gabriel"}  # fmt: skip


def _venda(client, vendas, formas, elementos=(CAIXA,), quantidade=1):
    """Orçamento com um móvel, enviado e fechado com entrada à vista para hoje."""
    orc = _orcamento(client, vendas)
    comodo = _comodo(client, vendas, orc)
    corpo = {"nome": "Aéreo da pia", "quantidade": quantidade,
             "projeto": {"nome": "Aéreo", "elementos": list(elementos)}}  # fmt: skip
    url = f"/orcamentos/{orc['id']}"
    r = client.post(f"{url}/comodos/{comodo['id']}/moveis", json=corpo, headers=vendas)
    assert r.status_code == 201, r.text
    total = client.get(f"{url}/proposta", headers=vendas).json()["total"]
    pix = [{"forma_id": formas["pix"], "valor": total}]
    client.patch(f"{url}/proposta", json={"pagamentos": pix}, headers=vendas)
    assert client.post(f"{url}/enviar", headers=vendas).status_code == 200
    linha = {"forma_id": formas["pix"], "valor": total, "vencimento": hoje().isoformat()}
    r = client.post(f"{url}/fechar-venda", json={"linhas": [linha]}, headers=vendas)
    assert r.status_code == 201, r.text
    return r.json()


def _receber_entrada(client, gerente, venda):
    parcelas = client.get("/pagamentos", params={"limite": 100}, headers=gerente).json()["itens"]
    parcela = next(p for p in parcelas if p["venda_id"] == venda["id"])
    dados = {"recebida_em": hoje().isoformat()}
    r = client.post(f"/pagamentos/{parcela['id']}/receber", data=dados, headers=gerente)
    assert r.status_code == 200, r.text


def _chapas_mdf(client, gerente, quantidade="3"):
    forn, chapa, _ = _base(client, gerente)
    corpo = {"material_chapa": "mdf", "espessura": "18"}
    client.patch(f"/catalogo/produtos/{chapa['id']}", json=corpo, headers=gerente)
    itens = [{"produto_id": chapa["id"], "quantidade": quantidade, "custo_unitario": "300"}]
    assert _nota(client, gerente, forn, itens).status_code == 201
    return chapa


def _enviar(client, h, venda):
    return client.post("/producao/ordens", params={"venda_id": venda["id"]}, headers=h)


def test_ordem_reserva_chapas_e_baixa_no_corte(client, auth, formas):
    vendas, gerente, marceneiro = auth("vendas"), auth("gerente"), auth("marceneiro")
    chapa = _chapas_mdf(client, gerente)
    venda = _venda(client, vendas, formas)
    r = _enviar(client, marceneiro, venda)
    assert r.status_code == 422 and "entrada" in r.json()["detail"]
    assert client.get("/producao/liberadas", headers=gerente).json() == []
    _receber_entrada(client, gerente, venda)
    liberadas = client.get("/producao/liberadas", headers=marceneiro).json()
    assert [v["codigo"] for v in liberadas] == [venda["codigo"]]
    assert _enviar(client, vendas, venda).status_code == 403

    r = _enviar(client, marceneiro, venda)
    assert r.status_code == 201, r.text
    ordem = r.json()
    assert ordem["codigo"] == f"OP-{hoje().year}-0001"
    assert ordem["etapa_nome"] == "Separar material" and ordem["proxima_etapa"] == "Corte"
    assert ordem["chapas_reservadas"] == 1 and ordem["pecas"] > 0
    assert ordem["moveis"][0]["nome"] == "Aéreo da pia"
    assert any("HDF" in c["descricao"] for c in ordem["a_comprar"])
    assert _produto_atual(client, gerente, chapa)["reservado"] == "1.00"
    assert client.get("/producao/liberadas", headers=gerente).json() == []
    assert _enviar(client, marceneiro, venda).status_code == 422

    resumo = client.get("/producao/resumo", headers=vendas).json()
    assert resumo["ordens_abertas"] == 1 and resumo["chapas_reservadas"] == 1
    plano = client.get(f"/producao/ordens/{ordem['id']}/plano", headers=vendas).json()
    (movel,) = plano["moveis"]
    assert movel["etiquetas"] and movel["montagem"] and movel["plano"]
    assert movel["projeto"]["elementos"][0]["id"] == "e1"
    assert "custo" not in str(plano) and "preco" not in str(plano)

    url = f"/producao/ordens/{ordem['id']}/avancar"
    assert client.post(url, headers=vendas).status_code == 403
    assert client.post(url, headers=marceneiro).json()["etapa_nome"] == "Corte"
    depois_corte = client.post(url, headers=marceneiro).json()
    assert depois_corte["chapas_reservadas"] == 0
    atual = _produto_atual(client, gerente, chapa)
    assert atual["saldo"] == "2.00" and atual["reservado"] == "0.00"
    movs = client.get("/estoque/movimentos", params={"tipo": "baixa"}, headers=gerente).json()
    assert movs["itens"][0]["referencia"] == ordem["codigo"]
    retalhos = client.get("/estoque/retalhos", headers=gerente).json()
    assert retalhos["total"] >= 1
    assert {r["origem"] for r in retalhos["itens"]} == {ordem["codigo"]}
    assert retalhos["itens"][0]["codigo"] == "R-0001"
    chapas = client.get("/estoque/chapas", headers=gerente).json()
    assert any(c["tipo"] == "retalho" for c in chapas)

    for _ in range(4):
        ultima = client.post(url, headers=marceneiro).json()
    assert ultima["etapa_nome"] == "Pronto para entrega" and ultima["concluida_em"]
    assert client.post(url, headers=marceneiro).status_code == 422
    prontas = client.get("/producao/ordens", params={"prontas": True}, headers=gerente).json()
    assert prontas["total"] == 1
    assert client.get("/producao/ordens", headers=gerente).json()["total"] == 0


def test_segunda_ordem_usa_retalho_e_compra_o_que_falta(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    _chapas_mdf(client, gerente, quantidade="1")
    primeira = _venda(client, vendas, formas)
    _receber_entrada(client, gerente, primeira)
    ordem = _enviar(client, gerente, primeira).json()
    url = f"/producao/ordens/{ordem['id']}/avancar"
    client.post(url, headers=gerente)
    client.post(url, headers=gerente)
    segunda = _venda(client, vendas, formas, quantidade=2)
    _receber_entrada(client, gerente, segunda)
    nova = _enviar(client, gerente, segunda).json()
    assert nova["codigo"] == f"OP-{hoje().year}-0002"
    assert nova["retalhos_reservados"] >= 1 and nova["chapas_reservadas"] == 0
    assert nova["a_comprar"]
    livres = client.get("/estoque/retalhos", params={"situacao": "reservado"}, headers=gerente)
    assert livres.json()["total"] == nova["retalhos_reservados"]


def test_vendedor_so_ve_ordens_das_suas_vendas(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    venda = _venda(client, gerente, formas)
    _receber_entrada(client, gerente, venda)
    ordem = _enviar(client, gerente, venda).json()
    assert client.get("/producao/ordens", headers=vendas).json()["total"] == 0
    assert client.get("/producao/marmoraria", headers=vendas).json()["total"] == 0
    assert client.get(f"/producao/ordens/{ordem['id']}", headers=vendas).status_code == 404
    assert client.get("/producao/ordens", headers=auth("marceneiro")).json()["total"] == 1


def test_tampo_de_pedra_vira_pedido_da_marmoraria(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    venda = _venda(client, vendas, formas, elementos=(CAIXA, TAMPO))
    _receber_entrada(client, gerente, venda)
    ordem = _enviar(client, gerente, venda).json()
    assert ordem["marmoraria"] == 1
    (pedido,) = client.get("/producao/marmoraria", headers=vendas).json()["itens"]
    assert pedido["codigo"] == f"MAR-{hoje().year}-001" and pedido["ordem"] == ordem["codigo"]
    assert pedido["etapa_nome"] == "Projeto enviado" and pedido["pedido"]["largura"] == 800
    url = f"/producao/marmoraria/{pedido['id']}/avancar"
    assert client.post(url, headers=vendas).status_code == 403
    for _ in range(4):
        ultimo = client.post(url, headers=gerente).json()
    assert ultimo["etapa_nome"] == "Instalado" and ultimo["instalado_em"]
    assert client.post(url, headers=gerente).status_code == 422
    instalados = client.get("/producao/marmoraria", params={"instalados": True}, headers=gerente)
    assert instalados.json()["total"] == 1


def test_venda_sem_movel_nao_vai_para_a_marcenaria(client, auth, formas):
    gerente = auth("gerente")
    r = client.post("/producao/ordens", params={"venda_id": str(hoje().year)}, headers=gerente)
    assert r.status_code == 422
    r = _enviar(client, gerente, {"id": "00000000-0000-0000-0000-000000000000"})
    assert r.status_code == 404
