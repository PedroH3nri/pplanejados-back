def test_so_gerente_le_auditoria(client, auth):
    novo = {"nome": "Rafael Souza", "funcao": "montador"}
    client.post("/equipe/funcionarios", json=novo, headers=auth("gerente"))
    for perfil in ("marceneiro", "vendas"):
        assert client.get("/auditoria", headers=auth(perfil)).status_code == 403
    r = client.get("/auditoria", headers=auth("gerente"))
    assert r.status_code == 200
    item = r.json()["itens"][0]
    assert item["acao"] == "criar"
    assert item["usuario_nome"] == "Marcos Gerente"
