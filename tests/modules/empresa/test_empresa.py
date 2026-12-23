"""Dados fiscais da empresa: só o gerente muda o regime, que decide CSOSN ou CST."""

from tests.modules.catalogo.test_catalogo import _categoria, _produto


def test_so_gerente_muda_o_regime(client, auth):
    corpo = {"regime_tributario": "presumido"}
    for perfil in ("marceneiro", "vendas"):
        assert client.put("/empresa/fiscal", json=corpo, headers=auth(perfil)).status_code == 403
    r = client.put("/empresa/fiscal", json=corpo, headers=auth("gerente"))
    assert r.status_code == 200, r.text
    assert r.json()["icms_por"] == "cst"
    assert r.json()["pis"] == "0.65" and r.json()["cofins"] == "3.00"


def test_padrao_e_simples(client, auth):
    r = client.get("/empresa/fiscal", headers=auth("vendas")).json()
    assert r["regime_tributario"] == "simples" and r["icms_por"] == "csosn"
    assert r["pis"] is None and r["uf"] == "PR"


def test_trocar_regime_muda_o_calculado_sem_apagar_o_proprio(client, auth):
    h = auth("gerente")
    cat = _categoria(client, h)
    p = _produto(client, h, cat, ncm="44111200").json()
    assert p["fiscal_completo"] is True

    client.put("/empresa/fiscal", json={"regime_tributario": "real"}, headers=h)
    p = client.get(f"/catalogo/produtos/{p['id']}", headers=h).json()
    assert p["fiscal_completo"] is False
    assert p["ncm"] == "44111200" and p["icms_cst"] == "101"
    assert p["pis_aliquota"] == "1.65" and p["cofins_aliquota"] == "7.60"
    assert p["campos_proprios"] == ["ncm"]


def test_cnpj_invalido(client, auth):
    corpo = {"cnpj": "11.111.111/1111-11"}
    assert client.put("/empresa/fiscal", json=corpo, headers=auth("gerente")).status_code == 422


def test_ajustes_da_equipe(client, auth):
    padrao = client.get("/empresa/ajustes", headers=auth("vendas")).json()
    assert padrao == {
        "unidade_medida": "mm",
        "lembrete_agenda_min": 60,
        "meta_mensal": None,
        "canal_gaveta_prof": 8,
        "canal_gaveta_alt": 10,
    }
    corpo = {"unidade_medida": "cm", "lembrete_agenda_min": None, "meta_mensal": "180000",
             "canal_gaveta_prof": 7, "canal_gaveta_alt": 12}  # fmt: skip
    assert client.put("/empresa/ajustes", json=corpo, headers=auth("marceneiro")).status_code == 403
    r = client.put("/empresa/ajustes", json=corpo, headers=auth("gerente"))
    assert r.status_code == 200, r.text
    lido = client.get("/empresa/ajustes", headers=auth("marceneiro")).json()
    assert lido["unidade_medida"] == "cm" and lido["lembrete_agenda_min"] is None
    assert lido["meta_mensal"] == "180000.00"
    assert (lido["canal_gaveta_prof"], lido["canal_gaveta_alt"]) == (7, 12)
    ruins = ({"unidade_medida": "m"}, {"lembrete_agenda_min": 45}, {"meta_mensal": "-1"},
             {"canal_gaveta_prof": 12}, {"canal_gaveta_alt": 2})  # fmt: skip
    for ruim in ruins:
        assert client.put("/empresa/ajustes", json=ruim, headers=auth("gerente")).status_code == 422
    assert client.get("/empresa/ajustes").status_code == 401
