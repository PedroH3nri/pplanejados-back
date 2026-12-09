"""Relatórios da operação: montagens, marcenaria, aproveitamento, estoque e compras."""

from tests.modules.compras.test_compras import _pedido
from tests.modules.estoque.test_estoque import _base, _nota
from tests.modules.montagens.test_montagens import entregar, montagem_pronta
from tests.modules.relatorios.test_relatorios import _abrir, _bloco


def test_lista_do_marceneiro(client, auth):
    chaves = [r["chave"] for r in client.get("/relatorios", headers=auth("marceneiro")).json()]
    assert chaves == ["obras", "marcenaria", "aproveitamento", "estoque", "compras"]
    gerente = [r["chave"] for r in client.get("/relatorios", headers=auth("gerente")).json()]
    assert "mapa" in gerente and gerente[-1] == "margem"


def test_montagens_e_marcenaria(client, auth, formas):
    gerente, marceneiro = auth("gerente"), auth("marceneiro")
    montagem = montagem_pronta(client, auth, formas)

    mapa = _abrir(client, gerente, "mapa")
    assert mapa["indicadores"][0]["valor"] == "1"
    (linha,) = _bloco(mapa, "Por bairro")["celulas"]
    assert linha[0] == montagem["bairro"] and linha[3] == "–"

    entregar(client, marceneiro, montagem)
    obras = _abrir(client, marceneiro, "obras")
    assert obras["indicadores"][0]["valor"] == "1"
    assert obras["indicadores"][1]["valor"] == "100%"
    (entregue,) = _bloco(obras, "Montagens entregues")["celulas"]
    assert entregue[0] == montagem["codigo"] and entregue[4] == "–"

    marc = _abrir(client, marceneiro, "marcenaria")
    assert marc["indicadores"][0]["valor"] == "1"
    assert marc["indicadores"][3]["valor"] == "0 ordens"
    assert len(_bloco(marc, "Ordens concluídas")["celulas"]) == 1

    aprov = _abrir(client, marceneiro, "aproveitamento")
    assert [i["rotulo"] for i in aprov["indicadores"]][0] == "Chapas baixadas"


def test_estoque_e_compras(client, auth):
    h = auth("marceneiro")
    forn, chapa, _ = _base(client, h)
    itens = [{"produto_id": chapa["id"], "quantidade": "2", "custo_unitario": "300"}]
    assert _nota(client, h, forn, itens).status_code == 201
    pedido = [{"produto_id": chapa["id"], "quantidade": "8"}]
    assert _pedido(client, h, forn, pedido).status_code == 201

    est = _abrir(client, h, "estoque")
    assert est["indicadores"][0]["valor"] == "R$ 600"
    assert est["indicadores"][3]["valor"] == "1 produto" and est["indicadores"][3]["alerta"]
    assert _bloco(est, "Abaixo do mínimo")["celulas"][0][0] == chapa["nome"]

    comp = _abrir(client, h, "compras")
    assert comp["indicadores"][1]["valor"] == "1"
    assert _bloco(comp, "Por fornecedor")["linhas"][0]["rotulo"] == forn["nome_fantasia"]
    (prazo,) = _bloco(comp, "Prazo de entrega")["celulas"]
    assert prazo[2] == "3 dias" and prazo[3] == "–"
    assert client.get("/relatorios/estoque", headers=auth("vendas")).status_code == 403
