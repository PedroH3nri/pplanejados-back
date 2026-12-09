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
