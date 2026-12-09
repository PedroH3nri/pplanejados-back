"""Rotas dos móveis salvos: guardar com medidas e preço, listar por ambiente, abrir e usar."""

from tests.modules.orcamentos.test_moveis import CAIXA

FOTO = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ=="


def _salvar(client, h, **extra):
    corpo = {"nome": "Aéreo da pia", "projeto": {"nome": "Aéreo", "elementos": [CAIXA]}} | extra
    return client.post("/montador/moveis-salvos", json=corpo, headers=h)


def test_guarda_com_medidas_preco_e_autor(client, auth):
    h = auth("vendas")
    r = _salvar(client, h, ambiente="Cozinhas", foto=FOTO)
    assert r.status_code == 201, r.text
    movel = r.json()
    assert movel["medidas"] == "800 × 700 × 350"
    assert movel["preco"] > 0 and movel["usos"] == 0 and movel["tem_foto"]
    assert movel["ambiente"] == "Cozinhas" and movel["autor"]
    assert client.get(f"/montador/moveis-salvos/{movel['id']}/foto", headers=h).json() == {
        "foto": FOTO
    }


def test_lista_filtra_por_ambiente_e_pagina(client, auth):
    h = auth("marceneiro")
    _salvar(client, h, ambiente="Cozinhas")
    _salvar(client, h, nome="Nicho da sala", ambiente="Salas")
    todos = client.get("/montador/moveis-salvos", headers=h).json()
    assert todos["total"] == 2 and todos["itens"][0]["nome"] == "Nicho da sala"
    salas = client.get("/montador/moveis-salvos", params={"ambiente": "Salas"}, headers=h).json()
    assert [m["nome"] for m in salas["itens"]] == ["Nicho da sala"]
    pagina = client.get(
        "/montador/moveis-salvos", params={"limite": 1, "deslocamento": 1}, headers=h
    )
    assert pagina.json()["itens"][0]["nome"] == "Aéreo da pia"
    r = client.get("/montador/moveis-salvos", params={"ambiente": "Garagem"}, headers=h)
    assert r.status_code == 422


def test_usar_conta_uso_e_abrir_nao(client, auth):
    h = auth("gerente")
    movel = _salvar(client, h).json()
    url = f"/montador/moveis-salvos/{movel['id']}"
    assert client.get(url, headers=h).json()["elementos"][0]["L"] == 800
    assert client.post(f"{url}/usar", headers=h).status_code == 200
    assert client.get("/montador/moveis-salvos", headers=h).json()["itens"][0]["usos"] == 1
    assert client.get("/montador/moveis-salvos/999", headers=h).status_code == 404
    assert client.post("/montador/moveis-salvos/999/usar", headers=h).status_code == 404


def test_rejeita_nome_com_tag_e_sem_login(client, auth):
    assert _salvar(client, auth("vendas"), nome="<b>x</b>").status_code == 422
    assert client.get("/montador/moveis-salvos").status_code == 401
