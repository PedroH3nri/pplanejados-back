"""Relatórios comerciais: lista por ação, vendas, funil, conversão, previsão, perdas e margem."""

from tests.modules.painel.test_painel import _levar, _negociacao, _venda_do_funil


def _abrir(client, h, chave, **params):
    r = client.get(f"/relatorios/{chave}", params=params, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def _bloco(rel, titulo):
    return next(b for b in rel["blocos"] if b["titulo"] == titulo)


def test_lista_por_acao(client, auth):
    gerente = [r["chave"] for r in client.get("/relatorios", headers=auth("gerente")).json()]
    assert gerente[:3] == ["vendas", "funil", "conversao"] and "margem" in gerente
    assert "vendas" not in [
        r["chave"] for r in client.get("/relatorios", headers=auth("marceneiro")).json()
    ]
    assert client.get("/relatorios", headers=auth("vendas")).status_code == 403
    assert client.get("/relatorios/vendas", headers=auth("marceneiro")).status_code == 404
    assert client.get("/relatorios/nada", headers=auth("gerente")).status_code == 404
    params = {"periodo": "7"}
    assert (
        client.get("/relatorios/vendas", params=params, headers=auth("gerente")).status_code == 422
    )


def test_vendas_funil_vendedores_e_origem(client, auth, formas, usuarios):
    vendas, gerente = auth("vendas"), auth("gerente")
    venda, cliente_id = _venda_do_funil(client, vendas, formas)
    aberta = _negociacao(client, vendas, cliente_id, 5000)
    _levar(client, vendas, aberta, "medicao")

    rel = _abrir(client, gerente, "vendas")
    assert rel["periodo"].startswith("últimos 30 dias")
    assert [i["rotulo"] for i in rel["indicadores"]][:2] == ["Fechado", "Vendas fechadas"]
    assert rel["indicadores"][1]["valor"] == "1"
    lista = _bloco(rel, "Vendas do período")
    assert lista["celulas"][0][0] == venda["codigo"] and lista["celulas"][0][2] == "Juliana"
    meses = _bloco(rel, "Fechado por mês")["linhas"]
    assert len(meses) == 6 and meses[-1]["destaque"] and meses[-1]["valor"] == venda["valor"]
    assert _bloco(rel, "Por vendedor")["linhas"][0]["rotulo"] == "Juliana"

    outro = str(usuarios["outro_vendedor"].id)
    filtrado = _abrir(client, gerente, "vendas", vendedor_id=outro)
    assert filtrado["indicadores"][1]["valor"] == "0"
    assert all(b["titulo"] != "Por vendedor" for b in filtrado["blocos"])

    funil = _abrir(client, gerente, "funil", periodo="90")
    barras = _bloco(funil, "Conversão por etapa")["linhas"]
    assert [b["valor"] for b in barras] == [2, 2, 1, 1, 1]
    tempo = _bloco(funil, "Tempo em cada etapa")["celulas"]
    assert tempo[0][:4] == ["Possível cliente", "2", "2", "100%"]
    assert tempo[0][4] == "0 dias"

    (linha,) = _bloco(_abrir(client, gerente, "vendedores"), "Vendedores no período")["celulas"]
    assert linha[0] == "Juliana" and linha[1] == "2" and linha[2] == "1" and linha[4] == "100%"
    origem = _abrir(client, gerente, "origem", periodo="ano")
    assert _bloco(origem, "Fechado por origem")["linhas"][0]["rotulo"] == "Indicação"


def test_conversao_previsao_perdas_e_margem(client, auth, formas):
    vendas, gerente = auth("vendas"), auth("gerente")
    _, cliente_id = _venda_do_funil(client, vendas, formas)
    aberta = _negociacao(client, vendas, cliente_id, 10000)
    _levar(client, vendas, aberta, "medicao", "projeto_3d")
    perdida = _negociacao(client, vendas, cliente_id, 8000)
    corpo = {"etapa": "perdido", "motivo": "preco"}
    r = client.post(f"/negociacoes/{perdida['id']}/etapa", json=corpo, headers=vendas)
    assert r.status_code == 200, r.text

    conv = _abrir(client, gerente, "conversao")
    assert [i["valor"] for i in conv["indicadores"][:2]] == ["1", "1"]
    assert _bloco(conv, "Conversão por ambiente")["linhas"][0]["texto"] == "100% · 1 de 1"

    prev = _abrir(client, gerente, "previsao")
    assert prev["periodo"] == "retrato de hoje"
    assert prev["indicadores"][2]["valor"] == "R$ 3.500"
    meta = {"meta_mensal": "100000"}
    assert client.put("/empresa/ajustes", json=meta, headers=gerente).status_code == 200
    com_meta = _abrir(client, gerente, "previsao")["indicadores"]
    assert com_meta[0]["valor"] == "R$ 100.000" and com_meta[0]["rotulo"].startswith("Meta de ")
    assert com_meta[1]["detalhe"].endswith("da meta")
    assert com_meta[3]["detalhe"].startswith("faltam") and com_meta[3]["alerta"]
    (linha,) = _bloco(prev, "Negociações abertas")["celulas"]
    assert linha[1:] == ["Projeto 3D", "R$ 10.000", "35%", "R$ 3.500"]

    perdas = _abrir(client, gerente, "perdas")
    motivo = _bloco(perdas, "Motivos de perda")
    assert motivo["linhas"][0]["rotulo"] == "Preço" and "R$ 8,0 mil" in motivo["dica"]

    margem = _abrir(client, gerente, "margem")
    assert margem["indicadores"][0]["valor"].endswith("%")
    assert _bloco(margem, "Margem por ambiente")["linhas"]
