"""Portfólio: projeto nasce de montagem entregue, fotos dela, publicar e o que o site lê."""

from tests.modules.montagens.test_montagens import PNG, entregar, montagem_pronta


def _montagem_com_fotos(client, auth, formas, n=2):
    """Montagem com n fotos, entregue no fim (devolve a montagem e os ids das fotos)."""
    marceneiro = auth("marceneiro")
    montagem = montagem_pronta(client, auth, formas)
    url = f"/montagens/{montagem['id']}/fotos"
    fotos = [
        client.post(url, files={"foto": ("a.png", PNG)}, headers=marceneiro).json()["id"]
        for _ in range(n)
    ]
    return montagem, fotos


def _corpo(montagem, fotos, **extra):
    return {
        "montagem_id": montagem["id"],
        "titulo": "Cozinha Ipê",
        "ambiente": "Cozinhas",
        "estilo": "Natural & acolhedor",
        "fotos": fotos,
        **extra,
    }


def test_projeto_so_de_montagem_entregue(client, auth, formas):
    gerente = auth("gerente")
    montagem, fotos = _montagem_com_fotos(client, auth, formas)
    r = client.post("/portfolio", json=_corpo(montagem, fotos), headers=gerente)
    assert r.status_code == 422 and "entregue" in r.json()["detail"]
    entregar(client, gerente, montagem)
    opcoes = client.get("/portfolio/opcoes", headers=gerente).json()
    assert opcoes["montagens"][0]["id"] == montagem["id"]
    assert len(opcoes["montagens"][0]["fotos"]) == 2
    assert client.get("/portfolio/opcoes", headers=auth("marceneiro")).status_code == 403

    ruim = _corpo(montagem, fotos, ambiente="Garagem")
    assert client.post("/portfolio", json=ruim, headers=gerente).status_code == 422
    repetida = _corpo(montagem, [fotos[0], fotos[0]])
    assert client.post("/portfolio", json=repetida, headers=gerente).status_code == 422
    alheia = _corpo(montagem, ["00000000-0000-0000-0000-000000000009"])
    assert client.post("/portfolio", json=alheia, headers=gerente).status_code == 422

    r = client.post("/portfolio", json=_corpo(montagem, fotos[::-1]), headers=auth("vendas"))
    assert r.status_code == 201, r.text
    projeto = r.json()
    assert projeto["publicado"] is False and projeto["fotos"] == fotos[::-1]
    assert projeto["fotos_da_montagem"] == fotos


def test_publicar_e_site_le_so_o_publicado(client, auth, formas):
    gerente, marceneiro = auth("gerente"), auth("marceneiro")
    montagem, fotos = _montagem_com_fotos(client, auth, formas)
    entregar(client, gerente, montagem)
    sem_foto = client.post("/portfolio", json=_corpo(montagem, []), headers=gerente).json()
    r = client.post(f"/portfolio/{sem_foto['id']}/publicar", headers=gerente)
    assert r.status_code == 422 and "foto" in r.json()["detail"]

    projeto = client.post("/portfolio", json=_corpo(montagem, fotos), headers=gerente).json()
    assert (
        client.post(f"/portfolio/{projeto['id']}/publicar", headers=marceneiro).status_code == 403
    )
    assert client.post(f"/portfolio/{projeto['id']}/publicar", headers=gerente).json()["publicado"]
    assert client.get("/portfolio", headers=marceneiro).json()["total"] == 2

    site = client.get("/publico/portfolio").json()
    assert site["total"] == 1
    (publico,) = site["itens"]
    assert set(publico) == {
        "id",
        "titulo",
        "ambiente",
        "estilo",
        "descricao",
        "fotos",
        "publicado_em",
    }
    assert client.get("/publico/portfolio", params={"ambiente": "Salas"}).json()["total"] == 0
    assert client.get("/publico/portfolio", params={"ambiente": "x"}).status_code == 422
    assert client.get(f"/publico/portfolio/{sem_foto['id']}").status_code == 404
    url = f"/publico/portfolio/{projeto['id']}/fotos"
    assert client.get(f"{url}/{fotos[0]}").status_code == 200
    assert client.get(f"/publico/portfolio/{sem_foto['id']}/fotos/{fotos[0]}").status_code == 404

    edicao = {k: v for k, v in _corpo(montagem, [fotos[1]], titulo="Cozinha Ipê 2").items()}
    edicao.pop("montagem_id")
    editado = client.put(f"/portfolio/{projeto['id']}", json=edicao, headers=gerente).json()
    assert editado["titulo"] == "Cozinha Ipê 2" and editado["fotos"] == [fotos[1]]
    assert client.get(f"{url}/{fotos[0]}").status_code == 404
    sem = {**edicao, "fotos": []}
    assert client.put(f"/portfolio/{projeto['id']}", json=sem, headers=gerente).status_code == 422

    client.delete(f"/montagens/{montagem['id']}/fotos/{fotos[1]}", headers=marceneiro)
    assert client.get(f"/publico/portfolio/{projeto['id']}").json()["fotos"] == []
    assert client.post(f"/portfolio/{projeto['id']}/tirar", headers=gerente).status_code == 200
    assert client.get("/publico/portfolio").json()["total"] == 0
