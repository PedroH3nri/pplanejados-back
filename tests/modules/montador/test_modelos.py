"""Rotas dos modelos de móvel: guardar, listar para todos, apagar e permissões."""

CAIXA = {"id": "e1", "tipo": "caixa", "x": 0, "y": 0, "z": 0, "L": 800, "A": 2100, "P": 560}
CAIXA |= {"e": 18, "D": 1, "N": 2, "n": 2, "R": 100, "nome": "Módulo 1"}
CABIDE = {"id": "e2", "tipo": "cabideiro", "x": 18, "y": 1700, "z": 0, "L": 382, "P": 540}
MODELO = {"nome": "Guarda-roupa 2 portas", "L": 800, "A": 2100, "P": 560}
MODELO |= {"elementos": [CAIXA, CABIDE], "ov": {"e1/lateral-1": {"tex": "freijo"}}}


def test_modelo_salvo_aparece_para_todos(client, auth):
    r = client.post("/montador/modelos", json=MODELO, headers=auth("vendas"))
    assert r.status_code == 201, r.text
    salvo = r.json()
    assert salvo["L"] == 800 and salvo["elementos"][1]["tipo"] == "cabideiro"
    lista = client.get("/montador/modelos", headers=auth("marceneiro")).json()
    assert [m["nome"] for m in lista] == ["Guarda-roupa 2 portas"]
    assert lista[0]["ov"] == {"e1/lateral-1": {"tex": "freijo"}}
    assert lista[0]["elementos"][0]["nome"] == "Módulo 1"


def test_modelo_invalido_e_recusado(client, auth):
    h = auth("vendas")
    assert (
        client.post("/montador/modelos", json=MODELO | {"elementos": []}, headers=h).status_code
        == 422
    )
    sujo = MODELO | {"nome": "<script>alert(1)</script>"}
    assert client.post("/montador/modelos", json=sujo, headers=h).status_code == 422
    estranho = MODELO | {"elementos": [CAIXA | {"tipo": "foguete"}]}
    assert client.post("/montador/modelos", json=estranho, headers=h).status_code == 422


def test_apagar_modelo_so_gerente_e_marceneiro(client, auth):
    mid = client.post("/montador/modelos", json=MODELO, headers=auth("vendas")).json()["id"]
    assert client.delete(f"/montador/modelos/{mid}", headers=auth("vendas")).status_code == 403
    assert client.delete(f"/montador/modelos/{mid}", headers=auth("gerente")).status_code == 204
    assert client.get("/montador/modelos", headers=auth("gerente")).json() == []
    assert client.delete(f"/montador/modelos/{mid}", headers=auth("gerente")).status_code == 404


def test_modelos_exigem_login(client):
    assert client.get("/montador/modelos").status_code == 401
