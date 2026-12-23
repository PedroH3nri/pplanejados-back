"""Rotas dos estilos e dos ambientes salvos: cadastro, versão, duplicar, apagar e permissões."""

from tests.modules.orcamentos.test_moveis import CAIXA

CAMA = {"id": "e9", "tipo": "aparelho", "ap": "cama", "x": 900, "y": 0, "z": 0, "rot": 0}
CAMA |= {"L": 1580, "A": 550, "P": 1980, "movel": "m1"}
PROJETO = {
    "nome": "Quarto",
    "amb": {
        "L": 3000,
        "P": 2500,
        "A": 2700,
        "nome": "Quarto do casal",
        "tipo": "quarto_casal",
        "estilo": "claro",
    },
    "moveis": [{"id": "m1", "nome": "Guarda-roupa"}],
    "elementos": [CAIXA | {"movel": "m1"}, CAMA],
}
NOVO_ESTILO = {
    "id": "colonial",
    "nome": "Rústico",
    "frente": "freijo",
    "interno": "freijo",
    "tampo": "sao-gabriel",
    "puxador": "meia-lua",
    "personalidade": "palhinha",
    "familia": "rustico",
}


def _salvar(client, h, **extra):
    corpo = {"nome": "Quarto do casal", "tipo": "quarto_casal", "estilo": "claro"} | extra
    return client.post("/montador/ambientes", json={"projeto": PROJETO} | corpo, headers=h)


def test_estilos_padrao_e_cadastro(client, auth):
    h = auth("marceneiro")
    ids = [e["id"] for e in client.get("/montador/estilos", headers=h).json()]
    assert ids[:7] == [
        "claro",
        "industrial",
        "americano",
        "japandi",
        "organico",
        "midcentury",
        "rustico",
    ]
    r = client.put("/montador/estilos/colonial", json=NOVO_ESTILO, headers=h)
    assert r.status_code == 200, r.text
    claro = client.get("/montador/estilos", headers=h).json()[0] | {"nome": "Claro da casa"}
    assert client.put("/montador/estilos/claro", json=claro, headers=h).status_code == 200
    estilos = {e["id"]: e for e in client.get("/montador/estilos", headers=h).json()}
    assert estilos["claro"]["nome"] == "Claro da casa" and "colonial" in estilos


def test_estilo_desativado_some_da_escolha(client, auth):
    h = auth("gerente")
    client.put("/montador/estilos/colonial", json=NOVO_ESTILO | {"ativo": False}, headers=h)
    ativos = [e["id"] for e in client.get("/montador/estilos", headers=h).json()]
    todos = client.get("/montador/estilos", params={"todos": True}, headers=h).json()
    assert "colonial" not in ativos and "colonial" in [e["id"] for e in todos]


def test_estilo_so_gerente_e_marceneiro_e_id_confere(client, auth):
    assert (
        client.put(
            "/montador/estilos/colonial", json=NOVO_ESTILO, headers=auth("vendas")
        ).status_code
        == 403
    )
    r = client.put("/montador/estilos/outro", json=NOVO_ESTILO, headers=auth("gerente"))
    assert r.status_code == 422


def test_salva_abre_e_atualiza_com_versao(client, auth):
    h = auth("vendas")
    r = _salvar(client, h, orcamento="ORC-2026-001", comodo="Suíte")
    assert r.status_code == 201, r.text
    amb = r.json()
    assert amb["versao"] == 1 and amb["moveis"] == 1 and amb["autor"]
    aberto = client.get(f"/montador/ambientes/{amb['id']}", headers=h).json()
    assert aberto["projeto"]["amb"]["tipo"] == "quarto_casal"
    corpo = {"nome": "Quarto novo", "tipo": "quarto_casal", "estilo": "industrial"}
    r = client.put(f"/montador/ambientes/{amb['id']}", json=corpo | {"projeto": PROJETO}, headers=h)
    assert r.json()["versao"] == 2 and r.json()["estilo"] == "industrial"


def test_lista_busca_tipo_e_pagina(client, auth):
    h = auth("marceneiro")
    _salvar(client, h, orcamento="ORC-2026-001")
    _salvar(client, h, nome="Cozinha da Ana", tipo="cozinha")
    todos = client.get("/montador/ambientes", headers=h).json()
    assert todos["total"] == 2 and todos["itens"][0]["nome"] == "Cozinha da Ana"
    busca = client.get("/montador/ambientes", params={"busca": "ORC-2026"}, headers=h).json()
    assert [a["nome"] for a in busca["itens"]] == ["Quarto do casal"]
    cozinhas = client.get("/montador/ambientes", params={"tipo": "cozinha"}, headers=h).json()
    assert cozinhas["total"] == 1
    pagina = client.get("/montador/ambientes", params={"limite": 1, "deslocamento": 1}, headers=h)
    assert pagina.json()["itens"][0]["nome"] == "Quarto do casal"
    assert (
        client.get("/montador/ambientes", params={"tipo": "garagem"}, headers=h).status_code == 422
    )


def test_duplicar_nao_muda_o_original(client, auth):
    h = auth("vendas")
    amb = _salvar(client, h).json()
    copia = client.post(f"/montador/ambientes/{amb['id']}/duplicar", headers=h)
    assert copia.status_code == 201
    assert copia.json()["nome"] == "Quarto do casal (cópia)" and copia.json()["versao"] == 1
    assert client.get("/montador/ambientes", headers=h).json()["total"] == 2
    assert client.post("/montador/ambientes/999/duplicar", headers=h).status_code == 404


def test_apagar_so_gerente_e_logico(client, auth):
    amb = _salvar(client, auth("vendas")).json()
    url = f"/montador/ambientes/{amb['id']}"
    assert client.delete(url, headers=auth("marceneiro")).status_code == 403
    h = auth("gerente")
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(url, headers=h).status_code == 404
    assert client.get("/montador/ambientes", headers=h).json()["total"] == 0
    assert client.delete(url, headers=h).status_code == 404


def test_rejeita_nome_com_tag_tipo_invalido_e_sem_login(client, auth):
    h = auth("vendas")
    assert _salvar(client, h, nome="<b>x</b>").status_code == 422
    assert _salvar(client, h, tipo="garagem").status_code == 422
    assert client.get("/montador/ambientes").status_code == 401
    assert client.get("/montador/estilos").status_code == 401
