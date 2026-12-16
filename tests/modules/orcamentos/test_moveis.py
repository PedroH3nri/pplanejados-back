"""Móveis do montador por cômodo: versões, custos escondidos de vendas e regras do rascunho."""

from tests.modules.orcamentos.test_orcamentos import _orcamento

CAIXA = {"id": "e1", "tipo": "caixa", "L": 800, "A": 700, "P": 350, "e": 18, "N": 1, "n": 2,
         "cfgPortas": [{"dob": 2}, {"dob": 2}], "puxModelo": "alca-160"}  # fmt: skip
PROJETO = {"nome": "Aéreo", "elementos": [CAIXA]}


def _comodo(client, h, orc):
    comodo = client.post(f"/orcamentos/{orc['id']}/comodos", headers=h).json()
    client.patch(
        f"/orcamentos/{orc['id']}/comodos/{comodo['id']}", json={"tipo": "Cozinha"}, headers=h
    )
    return comodo


def _salvar(client, h, orc, comodo, **extra):
    corpo = {"nome": "Aéreo da pia", "projeto": PROJETO} | extra
    return client.post(
        f"/orcamentos/{orc['id']}/comodos/{comodo['id']}/moveis", json=corpo, headers=h
    )


def test_movel_salvo_no_comodo_ganha_versoes(client, auth):
    h = auth("gerente")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    r = _salvar(client, h, orc, comodo, quantidade=2)
    assert r.status_code == 201, r.text
    v1 = r.json()
    assert (v1["item"], v1["versao"], v1["comodo_id"]) == (1, 1, comodo["id"])
    assert v1["preco_total"] > 0 and v1["custo_total"] > 0
    v2 = _salvar(client, h, orc, comodo, item=1, nome="Aéreo da pia maior").json()
    assert (v2["item"], v2["versao"]) == (1, 2)
    lista = client.get(f"/orcamentos/{orc['id']}/moveis", headers=h).json()
    assert [(m["item"], m["versao"], m["nome"]) for m in lista] == [(1, 2, "Aéreo da pia maior")]
    versoes = client.get(f"/orcamentos/{orc['id']}/moveis/1/versoes", headers=h).json()
    assert [v["versao"] for v in versoes] == [1, 2]
    assert versoes[0]["nome"] == "Aéreo da pia"
    projeto = client.get(f"/orcamentos/{orc['id']}/versoes/{v1['id']}/projeto", headers=h).json()
    assert projeto["projeto"]["elementos"][0]["L"] == 800


def test_vendas_nao_ve_custo_nem_muda_parametros(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    padrao = _salvar(client, h, orc, comodo).json()
    assert padrao["custo_total"] is None and padrao["margem_final"] is None
    barato = {"margem": 0, "minima": 0, "valorHora": 0, "frete": 0}
    tentativa = _salvar(client, h, orc, comodo, parametros=barato).json()
    assert tentativa["preco_total"] == padrao["preco_total"]
    dif = client.post(f"/orcamentos/{orc['id']}/versoes/{padrao['id']}/recalcular", headers=h)
    assert dif.status_code == 200
    assert dif.json()["linhas"] is None


def test_gerente_muda_parametros_mas_nao_a_margem_minima(client, auth):
    h = auth("gerente")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    padrao = _salvar(client, h, orc, comodo).json()
    menor = _salvar(client, h, orc, comodo, parametros={"margem": 10, "minima": 0}).json()
    assert menor["preco_total"] < padrao["preco_total"]
    assert menor["abaixo_minima"] is True


def test_item_de_outro_orcamento_e_comodo_removido(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    outro = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    salvo = _salvar(client, h, orc, comodo).json()
    comodo_outro = _comodo(client, h, outro)
    assert _salvar(client, h, outro, comodo_outro, item=1).status_code == 404
    assert _salvar(client, h, outro, comodo).status_code == 404
    url = f"/orcamentos/{outro['id']}/versoes/{salvo['id']}/projeto"
    assert client.get(url, headers=h).status_code == 404
    client.delete(f"/orcamentos/{orc['id']}/comodos/{comodo['id']}", headers=h)
    assert client.get(f"/orcamentos/{orc['id']}/moveis", headers=h).json() == []


def test_remover_item_e_carteira_de_outro_vendedor(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    _salvar(client, h, orc, comodo)
    outro_vendedor = auth("outro_vendedor")
    assert client.get(f"/orcamentos/{orc['id']}/moveis", headers=outro_vendedor).status_code == 404
    assert _salvar(client, outro_vendedor, orc, comodo).status_code == 404
    assert client.delete(f"/orcamentos/{orc['id']}/moveis/1", headers=h).status_code == 204
    assert client.get(f"/orcamentos/{orc['id']}/moveis", headers=h).json() == []
    assert client.delete(f"/orcamentos/{orc['id']}/moveis/1", headers=h).status_code == 404


def test_marceneiro_nao_salva_movel_no_orcamento(client, auth):
    h = auth("gerente")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    assert _salvar(client, auth("marceneiro"), orc, comodo).status_code == 403


def test_foto_da_obra_fica_no_item(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    _salvar(client, h, orc, comodo)
    url = f"/orcamentos/{orc['id']}/moveis/1/fotos-obra"
    corpo = {"foto": "data:image/jpeg;base64,AAAA", "legenda": "Parede da pia"}
    assert client.post(url, json=corpo, headers=h).status_code == 201
    fotos = client.get(url, headers=h).json()
    assert [f["legenda"] for f in fotos] == ["Parede da pia"]
    ruim = {"foto": "data:image/svg+xml;base64,PHN2Zz4=", "legenda": ""}
    assert client.post(url, json=ruim, headers=h).status_code == 422
    assert (
        client.post(
            f"/orcamentos/{orc['id']}/moveis/9/fotos-obra", json=corpo, headers=h
        ).status_code
        == 404
    )


def test_render_vai_para_a_proposta_do_item(client, auth):
    h = auth("vendas")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    _salvar(client, h, orc, comodo)
    url = f"/orcamentos/{orc['id']}/moveis/1/renders"
    corpo = {"imagem": "data:image/jpeg;base64,AAAA", "luz": "tarde", "legenda": "Vista da porta"}
    r = client.post(url, json=corpo, headers=h)
    assert r.status_code == 201, r.text
    assert r.json()["luz"] == "tarde"
    assert [x["legenda"] for x in client.get(url, headers=h).json()] == ["Vista da porta"]
    todos = client.get(f"/orcamentos/{orc['id']}/renders", headers=h).json()
    assert [x["item"] for x in todos] == [1]
    ruim = corpo | {"imagem": "data:image/svg+xml;base64,PHN2Zz4="}
    assert client.post(url, json=ruim, headers=h).status_code == 422
    assert client.post(url, json=corpo | {"luz": "lua"}, headers=h).status_code == 422
    outro = f"/orcamentos/{orc['id']}/moveis/9/renders"
    assert client.post(outro, json=corpo, headers=h).status_code == 404


def test_render_tem_limite_por_item_e_remove(client, auth):
    h = auth("gerente")
    orc = _orcamento(client, h)
    comodo = _comodo(client, h, orc)
    _salvar(client, h, orc, comodo)
    url = f"/orcamentos/{orc['id']}/moveis/1/renders"
    corpo = {"imagem": "data:image/png;base64,AAAA", "luz": "dia", "legenda": ""}
    ids = [client.post(url, json=corpo, headers=h).json()["id"] for _ in range(6)]
    assert client.post(url, json=corpo, headers=h).status_code == 422
    assert client.delete(f"{url}/{ids[0]}", headers=h).status_code == 204
    assert client.delete(f"{url}/{ids[0]}", headers=h).status_code == 404
    assert len(client.get(url, headers=h).json()) == 5
    assert client.post(url, json=corpo, headers=auth("marceneiro")).status_code == 403
